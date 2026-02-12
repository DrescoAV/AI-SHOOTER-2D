"""
Role-aware AI strategy focused on reliable combat and objective play:
- Sense: detect visible enemies and prioritize threats per role.
- Communicate: leaders broadcast focus/move; supports call assists.
- Decide: roles pick targets and positions based on mode objectives.
- Act: fire only when target is truly visible (cone + LOS + range).
- Objectives: survival hunts enemies, KOTH holds/contests the hill, CTF captures/defends flags.
- Destructible walls are cleared only when they block a higher-priority objective.
"""

import random
import math
from typing import List, Optional
from .entities import Agent, Obstacle
from .physics import Vector2D, Rectangle, circle_rectangle_collision, line_rectangle_intersection, clamp_position_to_bounds
from .constants import *
from .communication import create_message


class AIController:
    """Decision layer for a single agent: senses, moves, and coordinates attacks."""

    def __init__(self, agent: Agent):
        """Track runtime state for one agent across sensing, comms, and movement."""
        self.agent = agent
        self.current_target: Optional[Agent] = None
        self.last_seen_position: Optional[Vector2D] = None
        self.assist_position: Optional[Vector2D] = None
        self.move_order: Optional[Vector2D] = None
        self.move_order_source: Optional[str] = None
        self.move_order_timer: float = 0.0
        self.role_anchor: Optional[Vector2D] = None
        self.role_task: Optional[str] = None
        self.zone_anchor: Optional[Vector2D] = None
        self.zone_radius: float = 0.0
        self.hold_zone: bool = False
        self.target_obstacle: Optional[Obstacle] = None
        self.zone_broadcast_timer: float = 0.0
        self.help_call_timer: float = 0.0
        self.no_visual_timer = 0.0
        self.current_time = 0.0
        self.idle_anchor: Optional[Vector2D] = None
        self.idle_timer = 0.0
        self.idle_zone_half = 100
        self.idle_trigger = 3.5
        self.idle_fire_delay = 3.0
        self.roam_target: Optional[Vector2D] = None
        self.roam_timer = 0.0
        self.roam_interval = 4.2 + (self._agent_index() % 3) * 0.6
        self.patrol_target: Optional[Vector2D] = None
        self.patrol_timer = 0.0
        self.patrol_interval = 3.2 + (self._agent_index() % 3) * 0.6
        self.search_target: Optional[Vector2D] = None
        self.search_timer = 0.0
        self.search_interval = 2.8 + (self._agent_index() % 4) * 0.4
        self.search_phase = 0
        self.search_delay = 10.0
        self.decision_timer = 0.0
        self.decision_interval = 0.2
        self.turn_smooth = 0.15
        self.message_max_age = 2.0
        self.message_max_scan = 30
        self.damage_focus_duration = 2.0
        self.damage_focus_turn_rate = math.radians(360)
        self.stuck_time = 0.0
        self.last_pos = Vector2D(agent.position.x, agent.position.y)

    def update(self, all_agents: List[Agent], obstacles: List[Obstacle],
              dt: float, communication_network, game_time: Optional[float], game_mode) -> List[dict]:
        """Run one AI tick: gather signals, decide, and emit action hints."""
        if not self.agent.alive:
            return []

        current_time = game_time if game_time is not None else game_mode.tick_count * DELTA_TIME
        self.current_time = current_time
        actions = []
        self.zone_broadcast_timer = max(0.0, self.zone_broadcast_timer - dt)
        self.help_call_timer = max(0.0, self.help_call_timer - dt)
        if self.move_order_timer > 0:
            self.move_order_timer = max(0.0, self.move_order_timer - dt)
            if self.move_order_timer <= 0 and self.move_order_source == 'message':
                self.move_order = None
                self.move_order_source = None


        visible_enemies = self._get_visible_enemies(all_agents, obstacles)
        if visible_enemies:
            self.no_visual_timer = 0.0
        else:
            self.no_visual_timer += dt


        self.target_obstacle = None
        self.current_target = self._pick_target(visible_enemies, all_agents, game_mode)
        if self.current_target:
            self.last_seen_position = self.current_target.position
        else:

            if self.no_visual_timer > self._lost_target_timeout():
                self.last_seen_position = None


        self.decision_timer -= dt
        if self.decision_timer <= 0:
            self.decision_timer = self.decision_interval
            if self.current_target and self.agent.role == AGENT_ROLES['LEADER']:
                msg = create_message('FOCUS',
                                     agent_id=self.current_target.id,
                                     position=self.current_target.position.to_dict())
                communication_network.send_message(self.agent, msg, all_agents, current_time)
                actions.append({'type': 'focus_call', 'target': self.current_target.id})

                move_msg = create_message('MOVE', target=self.current_target.position.to_dict())
                communication_network.send_message(self.agent, move_msg, all_agents, current_time)
                self.move_order = self.current_target.position
                self.move_order_source = 'leader_focus'
            if self.agent.role == AGENT_ROLES['SUPPORT']:
                weak_ally = self._pick_ally_needing_support(all_agents)
                if weak_ally and weak_ally.hp < weak_ally.max_hp * 0.75 and random.random() < 0.4:
                    assist_msg = create_message('ASSIST',
                                                position=weak_ally.position.to_dict(),
                                                priority='high')
                    communication_network.send_message(self.agent, assist_msg, all_agents, current_time)
                    self.assist_position = weak_ally.position
            if random.random() < 0.1:
                status = create_message('STATUS',
                                        hp=self.agent.hp,
                                        ammo=self.agent.ammo,
                                        is_reloading=self.agent.is_reloading)
                communication_network.send_message(self.agent, status, all_agents, current_time)


        focus_target, assist_target, move_target, zone_target = self._process_messages(
            all_agents, obstacles, current_time
        )
        if focus_target:
            self.current_target = focus_target
            self.last_seen_position = focus_target.position
        if assist_target:
            self.assist_position = assist_target
        if move_target and not self.current_target:
            self.move_order = self._apply_message_offset(move_target)
            self.move_order_source = 'message'
            self.move_order_timer = 2.0
        if zone_target:
            self.zone_anchor = zone_target
            self.hold_zone = True
            if not self.current_target:
                self.move_order = zone_target
                self.move_order_source = 'zone'


        self._apply_objective_focus(game_mode, all_agents, obstacles, communication_network, game_time)
        self._assign_obstacle_clear_target(obstacles)


        desired_facing = self._drive_movement(all_agents, obstacles, dt, game_mode)

        if not visible_enemies and not self.current_target:
            damage_dir = self._recent_damage_direction(current_time)
            if damage_dir is not None:
                self.agent.rotate_towards(damage_dir, dt, turn_rate=self.damage_focus_turn_rate)
                desired_facing = damage_dir


        if self.current_target:
            if self._can_attack(self.current_target, obstacles):
                actions.append({'type': 'fire', 'target_id': self.current_target.id})
            else:
                self.current_target = None
        elif self.target_obstacle:
            if self._can_attack_obstacle(self.target_obstacle):
                actions.append({'type': 'fire', 'target_obstacle': self.target_obstacle.id})
            else:
                self.target_obstacle = None

        self._handle_stuck(obstacles, dt)


        if desired_facing:
            self._smooth_face(desired_facing, dt)

        return actions


    def _get_visible_enemies(self, all_agents: List[Agent], obstacles: List[Obstacle]) -> List[Agent]:
        """Return enemies that fall inside vision and line of sight checks."""
        visible = []
        for e in all_agents:
            if e.team_id == self.agent.team_id or not e.alive:
                continue
            dist = self.agent.position.distance_to(e.position)

            if dist < max(45, self.agent.radius * 3):
                visible.append(e)
                continue
            if self.agent.can_see(e.position, obstacles):
                visible.append(e)
        return visible

    def _pick_target(self, visible_enemies: List[Agent], all_agents: List[Agent], game_mode) -> Optional[Agent]:
        """Choose a visible enemy using role- and mode-aware scoring."""
        if not visible_enemies:
            return None
        return min(visible_enemies, key=lambda e: self._score_target(e, all_agents, game_mode))

    def _score_target(self, enemy: Agent, all_agents: List[Agent], game_mode) -> float:
        """Score a target for prioritization; lower is better."""
        dist = self.agent.position.distance_to(enemy.position)
        hp = enemy.hp
        role = self.agent.role
        objective_point = self._get_objective_point(game_mode, all_agents)
        objective_dist = enemy.position.distance_to(objective_point) if objective_point else 0.0
        weak_ally = self._pick_ally_needing_support(all_agents)
        ally_threat_dist = enemy.position.distance_to(weak_ally.position) if weak_ally else dist

        if role == AGENT_ROLES['ASSAULT']:
            score = dist * 0.7 + hp * 0.3
            if objective_point:
                score += objective_dist * 0.2
        elif role == AGENT_ROLES['TANK']:
            score = dist * 0.55 + hp * 0.2
            if objective_point:
                score += objective_dist * 0.9
        elif role == AGENT_ROLES['SUPPORT']:
            score = dist * 0.6 + hp * 0.2
            if weak_ally:
                score += ally_threat_dist * 0.9
        else:
            score = dist * 0.6 + hp * 0.4
            if objective_point:
                score += objective_dist * 0.5

        if dist < 80:
            score -= 25
        return score

    def _pick_destructible_target(self, obstacles: List[Obstacle]) -> Optional[Obstacle]:
        """Select nearest destructible obstacle in LOS/cone to clear paths."""
        candidates = []
        for obs in obstacles:
            if obs.destroyed or not getattr(obs, 'destructible', False):
                continue
            center = obs.rect.get_center()
            dist = self.agent.position.distance_to(center)
            if dist > self.agent.los_radius:
                continue

            from .physics import point_in_cone
            if not point_in_cone(center, self.agent.position, self.agent.direction, self.agent.los_angle, self.agent.los_radius):
                continue
            candidates.append((dist, obs))
        if not candidates:
            return None
        return min(candidates, key=lambda x: x[0])[1]

    def _process_messages(self, all_agents: List[Agent], obstacles: List[Obstacle], current_time: float):
        """Digest recent team messages into focus, assist, move, or zone orders."""
        if not self.agent.messages_received:
            return None, None, None, None
        recent = self.agent.messages_received[-self.message_max_scan:]
        focus_target = None
        assist_target = None
        move_target = None
        zone_target = None
        for msg in reversed(recent):
            msg_time = msg.get('timestamp')
            if msg_time is not None and current_time - msg_time > self.message_max_age:
                break
            content = msg.get('content', {})
            if content.get('type') == 'FOCUS':
                tid = content.get('agent_id')
                target = next((a for a in all_agents if a.id == tid and a.alive), None)

                if target and self.agent.can_see(target.position, obstacles):
                    focus_target = target
            elif content.get('type') == 'ASSIST' and content.get('position'):
                if self.agent.role in (AGENT_ROLES['SUPPORT'], AGENT_ROLES['TANK']):
                    pos = content.get('position')
                    assist_target = Vector2D(pos.get('x', 0), pos.get('y', 0))
            elif content.get('type') == 'MOVE' and content.get('target'):
                pos = content.get('target')
                move_target = Vector2D(pos.get('x', 0), pos.get('y', 0))
            elif content.get('type') == 'ZONE' and content.get('position'):
                pos = content.get('position')
                zone_target = Vector2D(pos.get('x', 0), pos.get('y', 0))
            if focus_target and assist_target and move_target and zone_target:
                break
        return focus_target, assist_target, move_target, zone_target

    def _recent_damage_direction(self, current_time: float) -> Optional[Vector2D]:
        """Return a facing direction if recently hit and no target is visible."""
        last_time = getattr(self.agent, 'last_damage_time', None)
        if last_time is None:
            return None
        if current_time - last_time > self.damage_focus_duration:
            return None
        direction = getattr(self.agent, 'last_damage_direction', None)
        if direction and direction.magnitude() > 0:
            return direction.normalize()
        return None

    def _time_since_last_fire(self) -> Optional[float]:
        """Return seconds since the agent last fired, or None if never."""
        last_fire = getattr(self.agent, 'last_fire_time', None)
        if last_fire is None:
            return None
        return max(0.0, self.current_time - last_fire)

    def _broadcast_zone_call(self, communication_network, all_agents: List[Agent], game_mode, game_time: Optional[float], status: str = 'contest'):
        """Notify teammates about the hill location using current comm topology."""
        if not communication_network or game_time is None:
            return
        if self.zone_broadcast_timer > 0:
            return
        zone = getattr(game_mode, 'zone', None)
        if not zone:
            return
        msg = create_message(
            'ZONE',
            position=zone.center.to_dict(),
            radius=getattr(zone, 'radius', 0),
            status=status,
            controlling_team=getattr(zone, 'controlling_team', None)
        )
        communication_network.send_message(self.agent, msg, all_agents, game_time)
        self.zone_broadcast_timer = 1.0

    def _broadcast_assist_call(self, position: Vector2D, priority: str, communication_network, all_agents: List[Agent], game_time: Optional[float]):
        """Send a throttled ASSIST call toward a position for any topology."""
        if not communication_network or game_time is None:
            return
        if self.help_call_timer > 0:
            return
        msg = create_message('ASSIST', position=position.to_dict(), priority=priority)
        communication_network.send_message(self.agent, msg, all_agents, game_time)
        self.help_call_timer = 1.0

    def _count_agents_in_zone(self, all_agents: List[Agent], zone) -> tuple:
        """Return (allies, enemies) inside a zone."""
        if not zone:
            return (0, 0)
        allies = 0
        enemies = 0
        for agent in all_agents:
            if not agent.alive:
                continue
            if agent.position.distance_to(zone.center) <= zone.radius:
                if agent.team_id == self.agent.team_id:
                    allies += 1
                else:
                    enemies += 1
        return (allies, enemies)

    def _nearest_enemy_to_point(self, all_agents: List[Agent], point: Vector2D, max_distance: Optional[float] = None) -> Optional[Agent]:
        """Return nearest enemy to a given point, optionally bounded by distance."""
        nearest = None
        nearest_dist = float('inf')
        for agent in all_agents:
            if agent.team_id == self.agent.team_id or not agent.alive:
                continue
            dist = agent.position.distance_to(point)
            if max_distance is not None and dist > max_distance:
                continue
            if dist < nearest_dist:
                nearest = agent
                nearest_dist = dist
        return nearest

    def _enemy_count_near_point(self, all_agents: List[Agent], point: Vector2D, radius: float) -> int:
        """Count enemy agents near a specific point."""
        count = 0
        for agent in all_agents:
            if agent.team_id == self.agent.team_id or not agent.alive:
                continue
            if agent.position.distance_to(point) <= radius:
                count += 1
        return count

    def _should_defend_base(self, threat_count: int, all_agents: List[Agent]) -> bool:
        """Return True if this agent is among the limited defenders when base is threatened."""
        if threat_count <= 0:
            return False
        allies = [a for a in all_agents if a.team_id == self.agent.team_id and a.alive]
        if not allies:
            return False
        defenders_needed = min(2, max(1, threat_count))

        def _role_rank(a: Agent):
            """Simple role priority used to pick defenders deterministically."""
            role = getattr(a, 'role', None)
            if role == AGENT_ROLES['TANK']:
                return 0
            if role == AGENT_ROLES['SUPPORT']:
                return 1
            if role == AGENT_ROLES['LEADER']:
                return 2
            return 3
        ordered = sorted(allies, key=lambda a: (_role_rank(a), a.id))
        assigned = set(a.id for a in ordered[:defenders_needed])
        return self.agent.id in assigned

    def _get_priority_point(self) -> Optional[Vector2D]:
        """Choose the highest-priority point we're trying to reach for obstacle clearing."""
        if self.last_seen_position:
            return self.last_seen_position
        if self.assist_position:
            return self.assist_position
        if self.move_order:
            return self.move_order
        if self.role_anchor:
            return self.role_anchor
        if self.zone_anchor:
            return self.zone_anchor
        return None

    def _find_blocking_destructible(self, target_point: Vector2D, obstacles: List[Obstacle]) -> Optional[Obstacle]:
        """Return a nearby destructible obstacle blocking the direct line to a point."""
        for obs in obstacles:
            if obs.destroyed or not getattr(obs, 'destructible', False):
                continue
            if not line_rectangle_intersection(self.agent.position, target_point, obs.rect):
                continue

            if self.agent.position.distance_to(obs.rect.get_center()) <= self.agent.los_radius * 0.8:
                return obs
        return None

    def _assign_obstacle_clear_target(self, obstacles: List[Obstacle]):
        """Only shoot destructible walls when they block a higher-priority objective."""
        if self.current_target:
            self.target_obstacle = None
            return
        target_point = self._get_priority_point()
        if not target_point:
            self.target_obstacle = None
            return
        blocking = self._find_blocking_destructible(target_point, obstacles)
        self.target_obstacle = blocking if blocking else None

    def _pick_ally_needing_support(self, all_agents: List[Agent]) -> Optional[Agent]:
        """Pick the ally with the lowest health nearby who is still alive."""
        allies = [a for a in all_agents if a.team_id == self.agent.team_id and a.alive and a.id != self.agent.id]
        if not allies:
            return None
        return min(allies, key=lambda a: (a.hp, self.agent.position.distance_to(a.position)))

    def _get_allies(self, all_agents: List[Agent]) -> List[Agent]:
        """Return alive allies including self."""
        return [a for a in all_agents if a.team_id == self.agent.team_id and a.alive]

    def _get_enemies(self, all_agents: List[Agent]) -> List[Agent]:
        """Return alive enemies."""
        return [a for a in all_agents if a.team_id != self.agent.team_id and a.alive]

    def _team_centroid(self, agents: List[Agent]) -> Vector2D:
        """Return the centroid of a list of agents; fallback to self position."""
        if not agents:
            return Vector2D(self.agent.position.x, self.agent.position.y)
        avg_x = sum(a.position.x for a in agents) / len(agents)
        avg_y = sum(a.position.y for a in agents) / len(agents)
        return Vector2D(avg_x, avg_y)

    def _clamp_point(self, point: Vector2D) -> Vector2D:
        """Clamp a point to map bounds with a small margin."""
        return clamp_position_to_bounds(point, MAP_WIDTH, MAP_HEIGHT, self.agent.radius + 6)

    def _boundary_push(self, position: Vector2D, buffer: float) -> Vector2D:
        """Return a push vector away from map edges inside the buffer."""
        if buffer <= 0:
            return Vector2D(0, 0)
        push = Vector2D(0, 0)
        if position.x < buffer:
            push = push + Vector2D((buffer - position.x) / buffer, 0)
        if position.x > MAP_WIDTH - buffer:
            push = push + Vector2D(-((position.x - (MAP_WIDTH - buffer)) / buffer), 0)
        if position.y < buffer:
            push = push + Vector2D(0, (buffer - position.y) / buffer)
        if position.y > MAP_HEIGHT - buffer:
            push = push + Vector2D(0, -((position.y - (MAP_HEIGHT - buffer)) / buffer))
        return push

    def _message_offset_radius(self) -> float:
        """Return a spread radius for MOVE message offsets."""
        role = self.agent.role
        if role == AGENT_ROLES['ASSAULT']:
            return 35
        if role == AGENT_ROLES['TANK']:
            return 45
        if role == AGENT_ROLES['SUPPORT']:
            return 60
        return 50

    def _apply_message_offset(self, target: Vector2D) -> Vector2D:
        """Offset MOVE targets so agents don't stack on the same point."""
        radius = self._message_offset_radius()
        idx = self._agent_index()
        angle = (idx * 1.7) % (2 * math.pi)
        offset = Vector2D(math.cos(angle), math.sin(angle)) * radius
        return self._clamp_point(target + offset)

    def _direction_to(self, origin: Vector2D, target: Optional[Vector2D], fallback: Optional[Vector2D] = None) -> Vector2D:
        """Return a normalized direction from origin to target."""
        if target is None:
            return fallback.normalize() if fallback and fallback.magnitude() > 0 else Vector2D(1, 0)
        vec = target - origin
        if vec.magnitude() == 0:
            return fallback.normalize() if fallback and fallback.magnitude() > 0 else Vector2D(1, 0)
        return vec.normalize()

    def _point_towards(self, origin: Vector2D, target: Optional[Vector2D], distance: float, lateral: float = 0.0) -> Vector2D:
        """Return a point from origin towards target with optional lateral offset."""
        direction = self._direction_to(origin, target, fallback=self.agent.direction)
        perp = Vector2D(-direction.y, direction.x)
        return self._clamp_point(origin + direction * distance + perp * lateral)

    def _point_away(self, origin: Vector2D, target: Optional[Vector2D], distance: float, lateral: float = 0.0) -> Vector2D:
        """Return a point from origin away from target with optional lateral offset."""
        direction = self._direction_to(target if target else origin, origin, fallback=self.agent.direction)
        perp = Vector2D(-direction.y, direction.x)
        return self._clamp_point(origin + direction * distance + perp * lateral)

    def _set_move_order(self, point: Vector2D, source: str, task: Optional[str], force: bool = False):
        """Assign a move order unless a message order is active (unless forced)."""
        if force or self.move_order_source != 'message':
            self.move_order = self._clamp_point(point)
            self.move_order_source = source
            if task:
                self.role_task = task

    def _lost_target_timeout(self) -> float:
        """Return how long a role keeps chasing a last seen target."""
        role = self.agent.role
        if role == AGENT_ROLES['ASSAULT']:
            base = 5.0
        elif role == AGENT_ROLES['SUPPORT']:
            base = 2.5
        elif role == AGENT_ROLES['TANK']:
            base = 3.5
        else:
            base = 3.5
        return min(base, self.search_delay)

    def _role_retreat_threshold(self) -> float:
        """Return HP ratio threshold below which the role tries to disengage."""
        role = self.agent.role
        if role == AGENT_ROLES['TANK']:
            return 0.25
        if role == AGENT_ROLES['ASSAULT']:
            return 0.35
        if role == AGENT_ROLES['SUPPORT']:
            return 0.5
        return 0.4

    def _ally_count_near_point(self, all_agents: List[Agent], point: Vector2D, radius: float) -> int:
        """Count allied agents near a specific point."""
        count = 0
        for agent in all_agents:
            if agent.team_id != self.agent.team_id or not agent.alive:
                continue
            if agent.position.distance_to(point) <= radius:
                count += 1
        return count

    def _should_retreat(self, all_agents: List[Agent]) -> bool:
        """Return True if the agent should fall back based on HP and local pressure."""
        hp_ratio = self.agent.hp / max(1.0, self.agent.max_hp)
        threshold = self._role_retreat_threshold()
        if hp_ratio > threshold:
            return False
        enemies_near = self._enemy_count_near_point(all_agents, self.agent.position, radius=180)
        allies_near = self._ally_count_near_point(all_agents, self.agent.position, radius=180)
        if hp_ratio <= threshold * 0.75:
            return True
        return enemies_near > allies_near

    def _get_retreat_point(self, all_agents: List[Agent], game_mode, team_center: Optional[Vector2D] = None,
                           enemy_center: Optional[Vector2D] = None) -> Vector2D:
        """Pick a safe fallback point based on the current mode."""
        if team_center is None:
            team_center = self._team_centroid(self._get_allies(all_agents))
        if enemy_center is None:
            enemies = self._get_enemies(all_agents)
            enemy_center = self._team_centroid(enemies) if enemies else None

        mode_name = getattr(game_mode, 'name', None)
        if mode_name == GAME_MODES['CTF']:
            base = getattr(game_mode, 'bases', {}).get(self.agent.team_id)
            if base:
                return self._clamp_point(base)

        if mode_name == GAME_MODES['KOTH']:
            zone = getattr(game_mode, 'zone', None)
            if zone:
                return self._point_away(zone.center, enemy_center or zone.center, zone.radius + 120)

        if enemy_center:
            return self._point_away(team_center, enemy_center, 140)
        return self._clamp_point(team_center)

    def _get_objective_point(self, game_mode, all_agents: List[Agent]) -> Optional[Vector2D]:
        """Return a key objective point for targeting logic."""
        if not game_mode:
            return None
        mode_name = getattr(game_mode, 'name', None)
        if mode_name == GAME_MODES['KOTH']:
            zone = getattr(game_mode, 'zone', None)
            return zone.center if zone else None
        if mode_name == GAME_MODES['CTF']:
            enemy_team = TEAM_2_ID if self.agent.team_id == TEAM_1_ID else TEAM_1_ID
            flags = getattr(game_mode, 'flags', {})
            enemy_flag = flags.get(enemy_team)
            own_flag = flags.get(self.agent.team_id)
            if own_flag and own_flag.carrier and own_flag.carrier.team_id != self.agent.team_id:
                return own_flag.carrier.position
            if enemy_flag and enemy_flag.carrier and enemy_flag.carrier.team_id == self.agent.team_id:
                return enemy_flag.carrier.position
            if enemy_flag:
                return enemy_flag.position
        if mode_name == GAME_MODES['SURVIVAL']:
            enemies = self._get_enemies(all_agents)
            if enemies:
                return self._team_centroid(enemies)
        return None

    def _pick_peel_assignment(self, all_agents: List[Agent], obstacles: List[Obstacle]):
        """Return (ally, enemy, peel_point) when a leader/support needs peeling."""
        candidates = []
        for ally in all_agents:
            if ally.team_id != self.agent.team_id or not ally.alive:
                continue
            if ally.role not in (AGENT_ROLES['LEADER'], AGENT_ROLES['SUPPORT']):
                continue
            enemy = self._nearest_enemy_to_point(all_agents, ally.position, max_distance=220)
            if not enemy:
                continue
            dist = ally.position.distance_to(enemy.position)
            if dist > 220:
                continue
            score = dist + (ally.hp / max(1.0, ally.max_hp)) * 40
            candidates.append((score, ally, enemy, dist))

        if not candidates:
            return None, None, None

        _, ally, enemy, dist = min(candidates, key=lambda item: item[0])
        peel_dist = min(95, max(50, dist * 0.6))
        peel_point = self._point_towards(ally.position, enemy.position, peel_dist)
        return ally, enemy, peel_point

    def _find_chokepoint_anchor(self, target_center: Vector2D, enemy_center: Optional[Vector2D],
                                obstacles: List[Obstacle], max_distance: float) -> Optional[Vector2D]:
        """Return an anchor near an obstacle that blocks the enemy->target path."""
        if not enemy_center:
            return None
        best = None
        best_dist = float('inf')
        for obs in obstacles:
            if obs.destroyed:
                continue
            if not line_rectangle_intersection(enemy_center, target_center, obs.rect):
                continue
            dist = obs.rect.get_center().distance_to(target_center)
            if dist <= max_distance and dist < best_dist:
                best = obs
                best_dist = dist
        if not best:
            return None
        center = best.rect.get_center()
        dir_to_target = target_center - center
        if dir_to_target.magnitude() == 0:
            dir_to_target = Vector2D(1, 0)
        offset = max(best.rect.width, best.rect.height) / 2 + self.agent.radius + 12
        return self._clamp_point(center + dir_to_target.normalize() * offset)

    def _ctf_lane_y(self) -> float:
        """Return the lane Y coordinate based on role."""
        if self.agent.role == AGENT_ROLES['ASSAULT']:
            return MAP_HEIGHT * (0.25 if self._agent_side_bias() > 0 else 0.75)
        return MAP_HEIGHT * 0.5

    def _ctf_lane_point(self, home_base: Optional[Vector2D], enemy_base: Optional[Vector2D],
                        lane_y: float, progress: float) -> Optional[Vector2D]:
        """Return a lane waypoint between bases."""
        if not home_base or not enemy_base:
            return None
        x = home_base.x + (enemy_base.x - home_base.x) * progress
        return self._clamp_point(Vector2D(x, lane_y))

    def _ctf_patrol_point(self, home_base: Optional[Vector2D], game_time: Optional[float]) -> Optional[Vector2D]:
        """Return a gentle patrol point around the base."""
        if not home_base:
            return None
        time_val = game_time if game_time is not None else 0.0
        idx = self._agent_index()
        angle = (time_val * 0.6 + idx * 1.3) % (2 * math.pi)
        radius = 110
        point = Vector2D(
            home_base.x + math.cos(angle) * radius,
            home_base.y + math.sin(angle) * radius
        )
        return self._clamp_point(point)

    def _standoff_distance(self, game_mode) -> float:
        """Range preference based on role and current task."""
        if self.agent.role == AGENT_ROLES['TANK']:
            base = 70
        elif self.agent.role == AGENT_ROLES['ASSAULT']:
            base = 80
        elif self.agent.role == AGENT_ROLES['SUPPORT']:
            base = 140
        else:
            base = 110

        if self.role_task in ('hold_zone', 'defend_base', 'escort_flag', 'capture_run', 'recover_flag'):
            return max(60, base - 15)
        if self.role_task in ('backline_support', 'support_zone'):
            return base + 20
        return base

    def _chase_speed_floor(self) -> float:
        """Minimum speed factor while actively pursuing or repositioning in combat."""
        role = self.agent.role
        if role == AGENT_ROLES['ASSAULT']:
            return 0.55
        if role == AGENT_ROLES['TANK']:
            return 0.45
        if role == AGENT_ROLES['SUPPORT']:
            return 0.3
        return 0.35

    def _can_attack(self, target: Agent, obstacles: List[Obstacle]) -> bool:
        """
        Allow firing if target is in range and the line to target is not blocked by an obstacle.
        This ignores minor cone misalignment so agents keep shooting in close quarters.
        """
        if not target.alive:
            return False
        dist = self.agent.position.distance_to(target.position)
        if dist > self.agent.los_radius:
            return False

        if dist < (self.agent.radius * 3):
            return True
        if self._has_clear_shot(target.position, obstacles):
            return True

        blocker = self._get_blocking_obstacle(target.position, obstacles)
        if blocker and blocker.destructible and not blocker.destroyed:
            return True
        return False

    def _can_attack_obstacle(self, obstacle: Obstacle) -> bool:
        """Allow shooting at a destructible obstacle directly."""
        if obstacle.destroyed or not obstacle.destructible:
            return False
        center = obstacle.rect.get_center()
        dist = self.agent.position.distance_to(center)
        if dist > self.agent.los_radius:
            return False
        return True

    def _has_clear_shot(self, target_pos: Vector2D, obstacles: List[Obstacle]) -> bool:
        """Return True if no obstacle blocks the line to the target."""
        for obs in obstacles:
            if obs.destroyed:
                continue
            if line_rectangle_intersection(self.agent.position, target_pos, obs.rect):
                return False
        return True

    def _get_blocking_obstacle(self, target_pos: Vector2D, obstacles: List[Obstacle]) -> Optional[Obstacle]:
        """Return obstacle blocking agent->target line, if any."""
        from .physics import line_rectangle_intersection
        for obs in obstacles:
            if obs.destroyed:
                continue
            if line_rectangle_intersection(self.agent.position, target_pos, obs.rect):
                return obs
        return None

    def _detour_around(self, obs_rect: Rectangle) -> Optional[Vector2D]:
        """
        Find a waypoint near obstacle corners to go around it.
        Choose the point closest to the target that avoids collision.
        """
        if not obs_rect:
            return None

        margin = max(obs_rect.width, obs_rect.height) / 2 + self.agent.radius + 25
        center = obs_rect.get_center()
        candidates = [
            Vector2D(obs_rect.x, obs_rect.y),
            Vector2D(obs_rect.x + obs_rect.width, obs_rect.y),
            Vector2D(obs_rect.x, obs_rect.y + obs_rect.height),
            Vector2D(obs_rect.x + obs_rect.width, obs_rect.y + obs_rect.height),
            Vector2D(obs_rect.x + obs_rect.width / 2, obs_rect.y),
            Vector2D(obs_rect.x + obs_rect.width / 2, obs_rect.y + obs_rect.height),
            Vector2D(obs_rect.x, obs_rect.y + obs_rect.height / 2),
            Vector2D(obs_rect.x + obs_rect.width, obs_rect.y + obs_rect.height / 2),
        ]

        valid_points: List[Vector2D] = []
        for c in candidates:
            dir_vec = c - center
            if dir_vec.magnitude() == 0:
                dir_vec = Vector2D(1, 0)
            point = center + dir_vec.normalize() * margin
            if not circle_rectangle_collision(point, self.agent.radius, obs_rect):
                valid_points.append(point)

        if not valid_points:
            return None

        if self.current_target:
            tgt = self.current_target.position
        elif self.last_seen_position:
            tgt = self.last_seen_position
        else:
            tgt = None

        if tgt:
            return min(valid_points, key=lambda p: p.distance_to(tgt))
        return random.choice(valid_points)

    def _can_see_zone(self, zone, obstacles: List[Obstacle]) -> bool:
        """Return True if the capture zone is within LOS or inside personal space."""
        center = zone.center
        dist = self.agent.position.distance_to(center)
        if dist <= zone.radius:
            return True
        if dist > (self.agent.los_radius + zone.radius):
            return False
        if self.agent.can_see(center, obstacles):
            return True

        ring_r = max(zone.radius - 6, 0)
        for ang in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
            pt = Vector2D(center.x + math.cos(ang) * ring_r, center.y + math.sin(ang) * ring_r)
            if self.agent.can_see(pt, obstacles):
                return True
        return False


    def _apply_objective_focus(self, game_mode, all_agents: List[Agent], obstacles: List[Obstacle], communication_network, game_time: Optional[float]):
        """Set move/target intents based on role and active game mode objectives."""
        if not game_mode:
            self.hold_zone = False
            self.zone_anchor = None
            self.zone_radius = 0.0
            self.role_anchor = None
            self.role_task = None
            return

        self.role_anchor = None
        self.role_task = None

        mode_name = getattr(game_mode, 'name', None)
        role = self.agent.role
        team_id = self.agent.team_id

        if mode_name != GAME_MODES['KOTH']:
            self.hold_zone = False
            self.zone_anchor = None
            self.zone_radius = 0.0

        allies = self._get_allies(all_agents)
        enemies = self._get_enemies(all_agents)
        team_center = self._team_centroid(allies)
        enemy_center = self._team_centroid(enemies) if enemies else None

        if self._should_retreat(all_agents):
            retreat_point = self._get_retreat_point(all_agents, game_mode, team_center, enemy_center)
            self._set_move_order(retreat_point, 'retreat', 'retreat', force=True)
            if self.current_target and self.agent.position.distance_to(self.current_target.position) > 90:
                self.current_target = None
            self.last_seen_position = None
            self.hold_zone = False
            self.zone_anchor = None
            return

        if mode_name == GAME_MODES['KOTH']:
            zone = getattr(game_mode, 'zone', None)
            if not zone:
                return
            zone_center = zone.center
            self.zone_radius = zone.radius
            sees_zone = self._can_see_zone(zone, obstacles)
            allies_in_zone, enemies_in_zone = self._count_agents_in_zone(all_agents, zone)
            enemy_dir = self._direction_to(zone_center, enemy_center or team_center, fallback=self.agent.direction)
            team_dir = self._direction_to(zone_center, team_center, fallback=self.agent.direction)

            if role == AGENT_ROLES['TANK']:
                self.zone_anchor = zone_center
                self.hold_zone = True
                if sees_zone:
                    status = 'hold' if zone.controlling_team == team_id else 'contest'
                    self._broadcast_zone_call(communication_network, all_agents, game_mode, game_time, status=status)
                peel_ally, peel_enemy, peel_point = self._pick_peel_assignment(all_agents, obstacles)
                if peel_point and peel_ally and (
                    peel_ally.position.distance_to(zone_center) <= zone.radius + 120
                    or enemies_in_zone > 0
                ):
                    self.role_anchor = peel_point
                    self.role_task = 'peel'
                    if peel_enemy and self.agent.can_see(peel_enemy.position, obstacles):
                        self.current_target = peel_enemy
                        self.last_seen_position = peel_enemy.position
                    if self.help_call_timer <= 0:
                        self._broadcast_assist_call(peel_ally.position, 'peel', communication_network, all_agents, game_time)
                    return
                chokepoint = self._find_chokepoint_anchor(zone_center, enemy_center, obstacles, self.zone_radius + 160)
                if chokepoint:
                    self.role_anchor = chokepoint
                    self.role_task = 'hold_chokepoint'
                else:
                    lateral = 20 * self._agent_side_bias()
                    edge_point = self._point_towards(zone_center, zone_center + enemy_dir, max(zone.radius - 15, 40), lateral)
                    self.role_anchor = edge_point
                    self.role_task = 'hold_edge'
                if enemies_in_zone > allies_in_zone and self.help_call_timer <= 0:
                    self._broadcast_assist_call(zone_center, 'zone_help', communication_network, all_agents, game_time)
                return

            if role == AGENT_ROLES['ASSAULT']:
                if enemies_in_zone > allies_in_zone or zone.controlling_team != team_id:
                    self._set_move_order(zone_center, 'objective', 'contest_zone')
                else:
                    lateral = 55 * self._agent_side_bias()
                    screen_point = self._point_towards(zone_center, zone_center + enemy_dir, zone.radius + 60, lateral)
                    self._set_move_order(screen_point, 'objective', 'screen_zone')
                if enemies_in_zone > allies_in_zone and self.help_call_timer <= 0:
                    self._broadcast_assist_call(zone_center, 'zone_help', communication_network, all_agents, game_time)
                return

            if role == AGENT_ROLES['LEADER']:
                lateral = 35 * self._agent_side_bias()
                edge_point = self._point_towards(zone_center, zone_center + enemy_dir, max(zone.radius - 15, 40), lateral)
                self.role_anchor = edge_point
                self.role_task = 'command_zone'
                if sees_zone:
                    status = 'hold' if zone.controlling_team == team_id else 'contest'
                    self._broadcast_zone_call(communication_network, all_agents, game_mode, game_time, status=status)
                return

            if role == AGENT_ROLES['SUPPORT']:
                weak_ally = self._pick_ally_needing_support(all_agents)
                if weak_ally and weak_ally.position.distance_to(zone_center) <= zone.radius + 140:
                    self.role_anchor = weak_ally.position
                else:
                    self.role_anchor = self._point_towards(zone_center, zone_center + team_dir, zone.radius + 70)
                self.role_task = 'support_zone'
                return

            return

        if mode_name == GAME_MODES['CTF']:
            enemy_team = TEAM_2_ID if team_id == TEAM_1_ID else TEAM_1_ID
            flags = getattr(game_mode, 'flags', {})
            bases = getattr(game_mode, 'bases', {})
            enemy_flag = flags.get(enemy_team)
            own_flag = flags.get(team_id)
            home_base = bases.get(team_id)
            enemy_base = bases.get(enemy_team)
            lane_y = self._ctf_lane_y()
            lane_attack = self._ctf_lane_point(home_base, enemy_base, lane_y, 0.65)
            lane_mid = self._ctf_lane_point(home_base, enemy_base, MAP_HEIGHT * 0.5, 0.5)
            lane_leader = self._ctf_lane_point(home_base, enemy_base, MAP_HEIGHT * 0.5, 0.35)

            if enemy_flag and enemy_flag.carrier and enemy_flag.carrier.id == self.agent.id:
                if home_base:
                    self._set_move_order(home_base, 'objective', 'capture_run', force=True)
                    self._broadcast_assist_call(home_base, 'escort_flag', communication_network, all_agents, game_time)
                return

            if own_flag and own_flag.carrier and own_flag.carrier.team_id != team_id:
                carrier = own_flag.carrier
                if carrier.alive:
                    if role == AGENT_ROLES['TANK'] and home_base and self.agent.position.distance_to(home_base) < 260:
                        self._set_move_order(home_base, 'objective', 'defend_base', force=True)
                    elif role == AGENT_ROLES['SUPPORT'] and home_base and self.agent.position.distance_to(home_base) < 220:
                        self.role_anchor = home_base
                        self.role_task = 'defend_base'
                    else:
                        self._set_move_order(carrier.position, 'objective', 'recover_flag')
                    self._broadcast_assist_call(carrier.position, 'defend_flag', communication_network, all_agents, game_time)
                else:
                    self._set_move_order(own_flag.position, 'objective', 'recover_flag', force=True)
                return

            if own_flag and own_flag.carrier is None and not own_flag.at_home:
                if role in (AGENT_ROLES['TANK'], AGENT_ROLES['SUPPORT'], AGENT_ROLES['LEADER']):
                    self._set_move_order(own_flag.position, 'objective', 'recover_flag', force=True)
                    return

            if enemy_flag and enemy_flag.carrier and enemy_flag.carrier.team_id == team_id:
                carrier = enemy_flag.carrier
                if home_base:
                    ahead = self._point_towards(carrier.position, home_base, 90, lateral=20 * self._agent_side_bias())
                else:
                    ahead = carrier.position
                if role == AGENT_ROLES['ASSAULT']:
                    self._set_move_order(ahead, 'objective', 'escort_flag')
                elif role == AGENT_ROLES['TANK']:
                    self.role_anchor = self._point_towards(carrier.position, home_base, 60) if home_base else carrier.position
                    self.role_task = 'escort_flag'
                elif role == AGENT_ROLES['LEADER']:
                    self.role_anchor = self._point_towards(team_center, carrier.position, 120)
                    self.role_task = 'escort_flag'
                else:
                    self.role_anchor = carrier.position
                    self.role_task = 'escort_flag'
                self._broadcast_assist_call(carrier.position, 'escort_flag', communication_network, all_agents, game_time)
                return

            if role == AGENT_ROLES['TANK'] and len(allies) == 1 and enemy_flag:

                if lane_attack and self.agent.position.distance_to(lane_attack) > 120 and self.agent.position.distance_to(enemy_flag.position) > 260:
                    self._set_move_order(lane_attack, 'lane', 'lane_attack', force=True)
                else:
                    self._set_move_order(enemy_flag.position, 'objective', 'attack_flag', force=True)
                return

            threat_point = own_flag.position if own_flag else home_base
            threat_count = self._enemy_count_near_point(all_agents, threat_point, radius=200) if threat_point else 0
            if threat_point and threat_count > 0 and self._should_defend_base(threat_count, all_agents):
                self._set_move_order(threat_point, 'objective', 'defend_base')
                self._broadcast_assist_call(threat_point, 'defend_base', communication_network, all_agents, game_time)
                return

            if role == AGENT_ROLES['ASSAULT']:
                if enemy_flag:
                    if lane_attack and self.agent.position.distance_to(lane_attack) > 120 and self.agent.position.distance_to(enemy_flag.position) > 260:
                        self._set_move_order(lane_attack, 'lane', 'lane_attack')
                    else:
                        self._set_move_order(enemy_flag.position, 'objective', 'attack_flag')
                    if self.agent.position.distance_to(enemy_flag.position) < 280:
                        self._broadcast_assist_call(enemy_flag.position, 'capture_flag', communication_network, all_agents, game_time)
                return

            if role == AGENT_ROLES['TANK']:
                peel_ally, peel_enemy, peel_point = self._pick_peel_assignment(all_agents, obstacles)
                if peel_point and home_base and peel_point.distance_to(home_base) <= 320:
                    self._set_move_order(peel_point, 'objective', 'peel')
                    if peel_enemy and self.agent.can_see(peel_enemy.position, obstacles):
                        self.current_target = peel_enemy
                        self.last_seen_position = peel_enemy.position
                    return
                if home_base:
                    if threat_count > 0:
                        chokepoint = self._find_chokepoint_anchor(home_base, enemy_base or enemy_center, obstacles, 240)
                        if chokepoint:
                            self.role_anchor = chokepoint
                        else:
                            self.role_anchor = self._point_towards(home_base, enemy_base or enemy_center, 120, lateral=20 * self._agent_side_bias())
                        self.role_task = 'defend_base'
                    else:
                        patrol = self._ctf_patrol_point(home_base, game_time)
                        self.role_anchor = patrol or home_base
                        self.role_task = 'patrol_base'
                return

            if role == AGENT_ROLES['LEADER']:
                if lane_leader:
                    self.role_anchor = lane_leader
                else:
                    self.role_anchor = self._point_towards(team_center, enemy_center, 140, lateral=20 * self._agent_side_bias())
                self.role_task = 'midfield'
                return

            if role == AGENT_ROLES['SUPPORT']:
                if threat_point and threat_count > 0:
                    self.role_anchor = threat_point
                    self.role_task = 'defend_base'
                else:
                    if lane_mid:
                        self.role_anchor = lane_mid
                        self.role_task = 'midfield_support'
                    else:
                        backline = self._point_away(team_center, enemy_base or enemy_center, 140, lateral=20 * self._agent_side_bias())
                        self.role_anchor = backline
                        self.role_task = 'backline_support'
                return

            return

        if mode_name == GAME_MODES['SURVIVAL']:
            if enemy_center is None:
                return
            lateral = 40 * self._agent_side_bias()
            frontline = self._point_towards(team_center, enemy_center, 200, lateral=lateral)
            midline = self._point_towards(team_center, enemy_center, 140, lateral=20 * self._agent_side_bias())
            backline = self._point_away(team_center, enemy_center, 150, lateral=20 * self._agent_side_bias())

            if role == AGENT_ROLES['ASSAULT']:
                self._set_move_order(frontline, 'objective', 'frontline_push')
            elif role == AGENT_ROLES['TANK']:
                peel_ally, peel_enemy, peel_point = self._pick_peel_assignment(all_agents, obstacles)
                if peel_point:
                    self.role_anchor = peel_point
                    self.role_task = 'peel'
                    if peel_enemy and self.agent.can_see(peel_enemy.position, obstacles):
                        self.current_target = peel_enemy
                        self.last_seen_position = peel_enemy.position
                else:
                    self.role_anchor = self._point_towards(team_center, enemy_center, 120, lateral=15 * self._agent_side_bias())
                    self.role_task = 'frontline_hold'
            elif role == AGENT_ROLES['LEADER']:
                self.role_anchor = midline
                self.role_task = 'midfield_command'
            else:
                weak_ally = self._pick_ally_needing_support(all_agents)
                if weak_ally and weak_ally.hp < weak_ally.max_hp * 0.75:
                    self.role_anchor = weak_ally.position
                else:
                    self.role_anchor = backline
                self.role_task = 'backline_support'

            if self.agent.hp < self.agent.max_hp * 0.35:
                self._broadcast_assist_call(self.agent.position, 'low_hp', communication_network, all_agents, game_time)
            return


    def _drive_movement(self, all_agents: List[Agent], obstacles: List[Obstacle], dt: float, game_mode) -> Optional[Vector2D]:
        """Pick where to move next and which direction to face based on goals."""
        desired_facing: Optional[Vector2D] = None
        standoff = self._standoff_distance(game_mode)
        speed_floor = 0.0
        busy = (self.current_target or self.last_seen_position or self.assist_position or self.hold_zone
                or self.move_order or self.role_anchor or self.target_obstacle)
        if busy:
            self.patrol_target = None
            self.patrol_timer = 0.0
            self.search_target = None
            self.search_timer = 0.0
            self.roam_target = None
            self.roam_timer = 0.0
            self.idle_anchor = None
            self.idle_timer = 0.0
        center_seek_active = self.no_visual_timer > self.search_delay and not busy
        if center_seek_active:
            self.roam_target = None
            self.roam_timer = 0.0
            self.idle_anchor = None
            self.idle_timer = 0.0
        roam_active = False
        if not busy and not center_seek_active:
            roam_active = self._update_idle_roam(obstacles, dt)
        if self.current_target and self.current_target.alive:
            to_target = self.current_target.position - self.agent.position
            dist = to_target.magnitude()
            desired = self.current_target.position
            if to_target.magnitude() > 0:
                desired_facing = to_target.normalize()

            can_attack = self._can_attack(self.current_target, obstacles)
            hold_min = standoff * 0.7
            hold_max = standoff * 1.1


            if can_attack and hold_min <= dist <= hold_max:
                desired = self.agent.position
            elif dist < hold_min:
                desired = self._point_away(self.agent.position, self.current_target.position, max(60, standoff * 0.6))
                speed_floor = self._chase_speed_floor()
            elif not can_attack and dist < hold_max:
                side = self._agent_side_bias()
                perpendicular = Vector2D(-to_target.y, to_target.x).normalize()
                desired = self.current_target.position + perpendicular * 45 * side


                blocking = self._get_blocking_obstacle(self.current_target.position, obstacles)
                if blocking:
                    detour = self._detour_around(blocking.rect)
                    if detour:
                        desired = detour
                        desired_facing = desired - self.agent.position
                speed_floor = self._chase_speed_floor()
            else:
                desired = self.current_target.position
                speed_floor = self._chase_speed_floor()

            if self.hold_zone and self.zone_anchor and self.zone_radius > 0:
                vec_to_desired = desired - self.zone_anchor
                limit = max(self.zone_radius - self.agent.radius * 0.5, 10)
                if vec_to_desired.magnitude() > limit:
                    desired = self.zone_anchor + vec_to_desired.normalize() * limit

            self.agent.target_position = desired
        elif self.target_obstacle and not self.target_obstacle.destroyed:
            center = self.target_obstacle.rect.get_center()
            to_target = center - self.agent.position
            desired_facing = to_target.normalize()

            desired = center - desired_facing * max(self.target_obstacle.rect.width, self.target_obstacle.rect.height, 30)
            self.agent.target_position = desired
        elif self.last_seen_position:

            dist_last = self.agent.position.distance_to(self.last_seen_position)
            if dist_last < 80:
                side = 1 if random.random() < 0.5 else -1
                offset = Vector2D(-self.agent.direction.y, self.agent.direction.x).normalize() * 60 * side
                self.agent.target_position = self.agent.position + offset
            else:
                self.agent.target_position = self.last_seen_position
        elif self.assist_position:
            self.agent.target_position = self.assist_position
        elif self.hold_zone and self.zone_anchor:

            self.agent.target_position = self.zone_anchor
        elif self.move_order:
            self.agent.target_position = self.move_order
        elif self.role_anchor:
            self.agent.target_position = self.role_anchor
        elif center_seek_active:
            self.agent.target_position = self._update_search_target(obstacles, dt)
            speed_floor = max(speed_floor, 0.25)
        elif roam_active:
            self.agent.target_position = self._update_roam_target(obstacles, dt)
            speed_floor = max(speed_floor, 0.25)
        elif self.agent.role == AGENT_ROLES['SUPPORT']:
            ally = self._pick_ally_needing_support(all_agents)
            if ally:
                self.agent.target_position = ally.position
        else:

            self.agent.target_position = self._update_patrol_target(obstacles, dt)

        self._move_with_separation(all_agents, obstacles, dt, min_speed_factor=speed_floor)
        return desired_facing

    def _move_with_separation(self, all_agents: List[Agent], obstacles: List[Obstacle], dt: float,
                              min_speed_factor: float = 0.0):
        """Advance toward the target while keeping distance from allies and walls."""
        if not self.agent.target_position:
            self.agent.stop()
            return

        sep = Vector2D(0, 0)
        for other in all_agents:
            if other.id == self.agent.id or not other.alive:
                continue
            dist = self.agent.position.distance_to(other.position)
            min_dist = self.agent.radius * 2.5
            if 0 < dist < min_dist:
                sep = sep + (self.agent.position - other.position).normalize() * (min_dist - dist)

        desired = self.agent.target_position - self.agent.position
        move_vec = desired + sep
        move_vec = self._avoid_walls(move_vec, obstacles)
        desired_distance = desired.magnitude()
        if desired_distance < 1 and sep.magnitude() > 0:
            desired_distance = min(80, max(30, sep.magnitude() * 1.2))
        if move_vec.magnitude() > 0 and desired_distance > 0:
            self.agent.target_position = self.agent.position + move_vec.normalize() * desired_distance
            self.agent.move_towards(self.agent.target_position, dt, min_speed_factor=min_speed_factor)
        else:
            self.agent.stop()


        from .physics import circle_rectangle_collision
        for obs in obstacles:
            if obs.destroyed:
                continue
            next_pos = self.agent.position + self.agent.velocity * dt
            if circle_rectangle_collision(next_pos, self.agent.radius, obs.rect):

                closest_x = max(obs.rect.x, min(next_pos.x, obs.rect.x + obs.rect.width))
                closest_y = max(obs.rect.y, min(next_pos.y, obs.rect.y + obs.rect.height))
                normal = Vector2D(next_pos.x - closest_x, next_pos.y - closest_y)
                if normal.magnitude() == 0:
                    normal = Vector2D(1, 0)
                normal = normal.normalize()
                tangent = Vector2D(-normal.y, normal.x) * self._agent_side_bias()
                slide_dir = (tangent * 0.8 + normal * 0.2).normalize()
                slide_target = self.agent.position + slide_dir * max(140, self.agent.speed * 1.2)
                self.agent.target_position = slide_target
                self.agent.velocity = slide_dir * (self.agent.speed * 0.8)
                break

        if self.agent.velocity.magnitude() > 0:
            target_dir = self.agent.velocity.normalize()
            self.agent.rotate_towards(target_dir, dt, turn_rate=math.radians(360))


        for obs in obstacles:
            if obs.destroyed:
                continue
            if circle_rectangle_collision(self.agent.position, self.agent.radius, obs.rect):
                nearest_x = max(obs.rect.x, min(self.agent.position.x, obs.rect.x + obs.rect.width))
                nearest_y = max(obs.rect.y, min(self.agent.position.y, obs.rect.y + obs.rect.height))
                push_dir = Vector2D(self.agent.position.x - nearest_x, self.agent.position.y - nearest_y)
                if push_dir.magnitude() == 0:
                    push_dir = Vector2D(1, 0)
                push_out = push_dir.normalize() * (self.agent.radius + 6)
                self.agent.position = Vector2D(nearest_x, nearest_y) + push_out
                self.agent.velocity = Vector2D(0, 0)
                self.agent.target_position = self.agent.position + push_out * 5
                break


        for obs in obstacles:
            if obs.destroyed or not self.agent.target_position:
                continue
            if circle_rectangle_collision(self.agent.target_position, self.agent.radius, obs.rect):
                center = obs.rect.get_center()
                away = (self.agent.target_position - center)
                if away.magnitude() == 0:
                    away = Vector2D(1, 0)
                margin = max(obs.rect.width, obs.rect.height) / 2 + self.agent.radius + 10
                self.agent.target_position = Vector2D(center.x, center.y) + away.normalize() * margin


        if self.assist_position and self.agent.position.distance_to(self.assist_position) < 20:
            self.assist_position = None
        if self.move_order and self.agent.position.distance_to(self.move_order) < 20:

            if not (self.hold_zone and self.zone_anchor and self.move_order.distance_to(self.zone_anchor) < 1):
                self.move_order = None
                self.move_order_source = None
        if self.target_obstacle and self.target_obstacle.destroyed:
            self.target_obstacle = None

    def _avoid_walls(self, move_vec: Vector2D, obstacles: List[Obstacle]) -> Vector2D:
        """Steer away from walls before colliding so agents glide along edges."""
        if move_vec.magnitude() == 0:
            return move_vec

        adjusted = Vector2D(move_vec.x, move_vec.y)
        look_dir = move_vec.normalize()
        lookahead = max(100, self.agent.radius * 2.5 + self.agent.speed * 0.15)
        look_point = self.agent.position + look_dir * lookahead
        soft_buffer = max(55, self.agent.radius * 2)

        for obs in obstacles:
            if obs.destroyed:
                continue
            rect = obs.rect
            closest_x = max(rect.x, min(self.agent.position.x, rect.x + rect.width))
            closest_y = max(rect.y, min(self.agent.position.y, rect.y + rect.height))
            closest = Vector2D(closest_x, closest_y)
            dist_now = self.agent.position.distance_to(closest)
            path_hits = line_rectangle_intersection(self.agent.position, look_point, rect)
            future_hits = circle_rectangle_collision(look_point, self.agent.radius, rect)
            near_wall = dist_now < soft_buffer
            if not path_hits and not future_hits and not near_wall and dist_now > (self.agent.radius + 14):
                continue

            away = (self.agent.position - closest)
            if away.magnitude() == 0:
                away = Vector2D(1, 0)
            away = away.normalize()
            push = max(self.agent.radius * 1.2, 20)
            if near_wall and not path_hits and not future_hits:
                push *= max(0.35, (soft_buffer - dist_now) / soft_buffer)
            adjusted = adjusted + away * push


            tangent = Vector2D(-away.y, away.x) * self._agent_side_bias() * (push * 0.35)
            adjusted = adjusted + tangent

        edge_buffer = max(80, self.agent.radius * 3)
        edge_push = self._boundary_push(self.agent.position, edge_buffer)
        if edge_push.magnitude() > 0:
            adjusted = adjusted + edge_push * max(60, self.agent.radius * 2.5)

        return adjusted

    def _smooth_face(self, desired_dir: Vector2D, dt: float):
        """Turn the agent gradually toward the desired direction vector."""
        if desired_dir.magnitude() == 0:
            return

        turn_rate = math.radians(360) * self.turn_smooth
        self.agent.rotate_towards(desired_dir, dt, turn_rate=turn_rate)


    def _handle_stuck(self, obstacles: List[Obstacle], dt: float):
        """Detect when stuck and redirect the agent."""
        displacement = self.agent.position.distance_to(self.last_pos)
        speed = self.agent.velocity.magnitude()
        distance_to_target = None
        if self.agent.target_position:
            distance_to_target = self.agent.position.distance_to(self.agent.target_position)

        if (self.agent.target_position and displacement < 0.8
                and (speed < 1 or (distance_to_target is not None and distance_to_target > 22))):
            self.stuck_time += dt
        else:
            self.stuck_time = 0.0

        if self.stuck_time > 0.45:

            nearest = None
            nearest_dist = float('inf')
            for obs in obstacles:
                if obs.destroyed:
                    continue
                center = obs.rect.get_center()
                d = self.agent.position.distance_to(center)
                if d < nearest_dist:
                    nearest_dist = d
                    nearest = center
            escape_dir = Vector2D(0, 0)
            if nearest:
                away = (self.agent.position - nearest)
                if away.magnitude() == 0:
                    away = Vector2D(1, 0)
                away = away.normalize()
                tangent = Vector2D(-away.y, away.x) * self._agent_side_bias()
                escape_dir = escape_dir + away * 1.4 + tangent * 0.6
            edge_buffer = max(90, self.agent.radius * 4)
            edge_push = self._boundary_push(self.agent.position, edge_buffer)
            if edge_push.magnitude() > 0:
                escape_dir = escape_dir + edge_push * 1.6
            if escape_dir.magnitude() == 0:
                center = Vector2D(MAP_WIDTH * 0.5, MAP_HEIGHT * 0.5)
                escape_dir = self._direction_to(self.agent.position, center, fallback=Vector2D(1, 0))
            escape_distance = max(140, self.agent.radius * 7)
            self.agent.target_position = self._clamp_point(
                self.agent.position + escape_dir.normalize() * escape_distance
            )
            self.patrol_target = None
            self.patrol_timer = 0.0
            self.search_target = None
            self.search_timer = 0.0
            self.roam_target = None
            self.roam_timer = 0.0
            self.idle_anchor = None
            self.idle_timer = 0.0
            self.stuck_time = 0.0


        self.last_pos = Vector2D(self.agent.position.x, self.agent.position.y)

    def _update_idle_roam(self, obstacles: List[Obstacle], dt: float) -> bool:
        """Detect idle clustering and enable long-range roaming."""
        if self.no_visual_timer <= 0:
            self.idle_anchor = None
            self.idle_timer = 0.0
            return False

        time_since_fire = self._time_since_last_fire()
        if time_since_fire is not None and time_since_fire < self.idle_fire_delay:
            self.idle_anchor = None
            self.idle_timer = 0.0
            return False

        if self.roam_target:
            return True

        if self.idle_anchor is None:
            self.idle_anchor = Vector2D(self.agent.position.x, self.agent.position.y)
            self.idle_timer = 0.0
            return False

        if (abs(self.agent.position.x - self.idle_anchor.x) > self.idle_zone_half
                or abs(self.agent.position.y - self.idle_anchor.y) > self.idle_zone_half):
            self.idle_anchor = Vector2D(self.agent.position.x, self.agent.position.y)
            self.idle_timer = 0.0
            return False

        self.idle_timer += dt
        if self.idle_timer >= self.idle_trigger:
            self.roam_target = self._pick_roam_spot(obstacles)
            self.roam_timer = random.uniform(self.roam_interval, self.roam_interval + 2.0)
            self.patrol_target = None
            self.patrol_timer = 0.0
            self.idle_anchor = None
            self.idle_timer = 0.0
            return True

        return False

    def _update_roam_target(self, obstacles: List[Obstacle], dt: float) -> Vector2D:
        """Pick or refresh a long-range roaming target across the map."""
        self.roam_timer = max(0.0, self.roam_timer - dt)
        if self.roam_target and self.agent.position.distance_to(self.roam_target) < 40:
            self.roam_timer = 0.0
        if self.roam_target is None or self.roam_timer <= 0:
            self.roam_target = self._pick_roam_spot(obstacles)
            self.roam_timer = random.uniform(self.roam_interval, self.roam_interval + 2.0)
        return self.roam_target

    def _pick_roam_spot(self, obstacles: List[Obstacle]) -> Vector2D:
        """Pick a far patrol point to force map-wide coverage."""
        clearance = self.agent.radius + 28
        min_distance = 260
        for _ in range(8):
            candidate = Vector2D(
                random.uniform(100, MAP_WIDTH - 100),
                random.uniform(100, MAP_HEIGHT - 100)
            )
            if candidate.distance_to(self.agent.position) < min_distance:
                continue
            if self._point_has_clearance(candidate, obstacles, clearance):
                return candidate
        return self._pick_patrol_spot(obstacles)

    def _update_search_target(self, obstacles: List[Obstacle], dt: float) -> Vector2D:
        """Pick or refresh a search target around the map center."""
        self.search_timer = max(0.0, self.search_timer - dt)
        if self.search_target and self.agent.position.distance_to(self.search_target) < 35:
            self.search_timer = 0.0
        if self.search_target is None or self.search_timer <= 0:
            self.search_phase += 1
            self.search_target = self._pick_center_search_spot(obstacles)
            self.search_timer = random.uniform(self.search_interval, self.search_interval + 1.4)
        return self.search_target

    def _pick_center_search_spot(self, obstacles: List[Obstacle]) -> Vector2D:
        """Pick a point near the map center for idle searching."""
        center = Vector2D(MAP_WIDTH * 0.5, MAP_HEIGHT * 0.5)
        base_radius = 90 + (self._agent_index() % 4) * 35
        angle = (self.search_phase * 1.15 + self._agent_index() * 1.6) % (2 * math.pi)
        candidate = Vector2D(
            center.x + math.cos(angle) * base_radius,
            center.y + math.sin(angle) * base_radius
        )
        candidate = self._clamp_point(candidate)
        clearance = self.agent.radius + 26
        if self._point_has_clearance(candidate, obstacles, clearance):
            return candidate

        spread_x = MAP_WIDTH * 0.22
        spread_y = MAP_HEIGHT * 0.22
        for _ in range(6):
            candidate = Vector2D(
                random.uniform(center.x - spread_x, center.x + spread_x),
                random.uniform(center.y - spread_y, center.y + spread_y)
            )
            if self._point_has_clearance(candidate, obstacles, clearance):
                return candidate
        return candidate

    def _update_patrol_target(self, obstacles: List[Obstacle], dt: float) -> Vector2D:
        """Pick or refresh a patrol target so idle agents keep moving."""
        self.patrol_timer = max(0.0, self.patrol_timer - dt)
        if self.patrol_target and self.agent.position.distance_to(self.patrol_target) < 35:
            self.patrol_timer = 0.0
        if self.patrol_target is None or self.patrol_timer <= 0:
            self.patrol_target = self._pick_patrol_spot(obstacles)
            self.patrol_timer = random.uniform(self.patrol_interval, self.patrol_interval + 1.6)
        return self.patrol_target

    def _pick_patrol_spot(self, obstacles: List[Obstacle]) -> Vector2D:
        """Pick a random patrol point that isn't hugging a wall."""
        clearance = self.agent.radius + 32
        for _ in range(6):
            candidate = Vector2D(
                random.uniform(120, MAP_WIDTH - 120),
                random.uniform(120, MAP_HEIGHT - 120)
            )
            if self._point_has_clearance(candidate, obstacles, clearance):
                return candidate
        return candidate

    def _point_has_clearance(self, point: Vector2D, obstacles: List[Obstacle], clearance: float) -> bool:
        """Check if a candidate patrol point sits far enough from obstacles."""
        for obs in obstacles:
            if obs.destroyed:
                continue
            rect = obs.rect
            closest_x = max(rect.x, min(point.x, rect.x + rect.width))
            closest_y = max(rect.y, min(point.y, rect.y + rect.height))
            closest = Vector2D(closest_x, closest_y)
            if point.distance_to(closest) <= clearance:
                return False
        return True

    def _agent_side_bias(self) -> int:
        """Deterministic left/right bias so agents pick a side when wall-sliding."""
        try:
            idx = int(str(self.agent.id).split('_')[-1])
        except Exception:
            idx = 0
        return 1 if idx % 2 == 0 else -1

    def _agent_index(self) -> int:
        """Return a stable numeric index derived from the agent id."""
        try:
            return int(str(self.agent.id).split('_')[-1])
        except Exception:
            return 0
