"""
Game Engine module - coordinates all core game components.
Handles update loop, collisions, AI, communication, game modes, and logging.
"""

import time
from typing import List, Optional, Dict, Any
from .physics import Vector2D, circle_circle_collision, circle_rectangle_collision
from .entities import Agent, Projectile, Obstacle, find_safe_spawn
from .game_modes import GameMode, SurvivalMode, KOTHMode, CTFMode
from .communication import CommunicationNetwork
from .ai_strategy import AIController
from .constants import *
from .logger import GameLogger



class GameEngine:
    """Core engine that runs the entire game."""
    
    def __init__(self, game_mode: GameMode, communication_network: CommunicationNetwork,
                 agents: List[Agent], obstacles: List[Obstacle]):
        """
        Initialize the game engine.
        
        Args:
            game_mode: Game mode (Survival, KOTH, CTF)
            communication_network: Communication network between agents
            agents: List of agents
            obstacles: Lista de obstacole
        """
        self.game_mode = game_mode
        self.communication_network = communication_network
        self.agents = agents
        self.initial_obstacles_data = [
            {
                'x': obs.rect.x,
                'y': obs.rect.y,
                'width': obs.rect.width,
                'height': obs.rect.height,
                'destructible': obs.destructible,
                'hp': obs.max_hp
            } for obs in obstacles
        ]
        self.obstacles = [Obstacle(**data) for data in self.initial_obstacles_data]
        self.projectiles: List[Projectile] = []
        
        self.ai_controllers = {agent.id: AIController(agent) for agent in agents}
        
        self.logger = GameLogger()
        
        self.tick = 0
        self.game_time = 0.0
        self.running = False
        self.paused = False
        
        self.state_history = []

        self.team_wins = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        if hasattr(self.game_mode, "_winner_counted"):
            self.game_mode._winner_counted = False
    
    def start(self):
        """Start the game."""
        self.running = True
        self.paused = False
        self.logger.log_event('game_start', {
            'mode': self.game_mode.name,
            'agents': [a.id for a in self.agents],
            'tick': self.tick
        })
    
    def stop(self):
        """Stop the game."""
        self.running = False
        self.logger.log_event('game_stop', {
            'tick': self.tick,
            'winner': self.game_mode.winner
        })
    
    def pause(self):
        """Pause the game."""
        self.paused = True
    
    def resume(self):
        """Resume the game."""
        self.paused = False
    
    def step(self, dt: float = DELTA_TIME, force: bool = False):
        """Execute a single tick/frame with delta time."""
        if (not self.running or self.paused) and not force:
            return
        
        self._update_respawn_timers(dt)

        for agent in self.agents:
            agent.update(dt)
        
        for agent_id, controller in self.ai_controllers.items():
            agent = next((a for a in self.agents if a.id == agent_id), None)
            if agent and agent.alive:

                if not self.game_mode.game_over:
                    actions = controller.update(
                        self.agents,
                        self.obstacles,
                        dt,
                        self.communication_network,
                        self.game_time,
                        self.game_mode
                    )
                else:
                    actions = []
                
                for action in actions:
                    self.logger.log_event('agent_action', {
                        'agent_id': agent.id,
                        'action': action,
                        'tick': self.tick
                    })
        
        for projectile in self.projectiles[:]:
            projectile.update(dt)
            
            if not projectile.active:
                self.projectiles.remove(projectile)
                continue
            
            for obstacle in self.obstacles:
                if obstacle.destroyed:
                    continue
                hit_rect = circle_rectangle_collision(projectile.position, projectile.radius, obstacle.rect)

                if not hit_rect:
                    from .physics import line_rectangle_intersection
                    hit_rect = line_rectangle_intersection(projectile.prev_position, projectile.position, obstacle.rect)

                if hit_rect:
                    projectile.active = False
                    
                    if obstacle.take_damage(projectile.damage):
                        self.logger.log_event('obstacle_destroyed', {
                            'obstacle_id': obstacle.id,
                            'tick': self.tick
                        })
                    break
            
            if not projectile.active:
                continue
            
            for agent in self.agents:
                if not agent.alive or agent.team_id == projectile.team_id:
                    continue

                if agent.id == projectile.owner_id:
                    continue
                if circle_circle_collision(projectile.position, projectile.radius,
                                           agent.position, agent.radius):
                    projectile.active = False
                    owner = next((a for a in self.agents if a.id == projectile.owner_id), None)
                    if owner:
                        damage_dir = owner.position - agent.position
                    else:
                        damage_dir = Vector2D(-projectile.direction.x, -projectile.direction.y)
                    agent.record_damage(damage_dir, self.game_time)

                    killed = agent.take_damage(projectile.damage, projectile.owner_id)

                    if owner:
                        owner.damage_dealt += int(projectile.damage)
                        if killed:
                            owner.kills += 1
                    
                    self.logger.log_event('agent_hit', {
                        'victim_id': agent.id,
                        'attacker_id': projectile.owner_id,
                        'damage': projectile.damage,
                        'killed': killed,
                        'tick': self.tick
                    })
                    
                    if killed:
                        self.logger.log_event('agent_killed', {
                            'victim_id': agent.id,
                            'killer_id': projectile.owner_id,
                            'tick': self.tick
                        })
                        self._handle_agent_death(agent)
                    
                    break
        
        for agent in self.agents:
            if not agent.alive:
                continue
            controller = self.ai_controllers.get(agent.id)
            can_shoot = False
            target = controller.current_target if controller else None
            target_obstacle = controller.target_obstacle if controller else None
            if controller and target and controller._can_attack(target, self.obstacles):
                can_shoot = True
            elif controller and target_obstacle and controller._can_attack_obstacle(target_obstacle):
                can_shoot = True
                target = None
            else:

                for other in self.agents:
                    if other.team_id == agent.team_id or not other.alive:
                        continue
                    if agent.can_see(other.position, self.obstacles):
                        target = other
                        can_shoot = True
                        break
            if not can_shoot:
                continue

            projectile = agent.fire()
            if projectile:
                agent.last_fire_time = self.game_time
                self.projectiles.append(projectile)
                self.logger.log_event('projectile_fired', {
                    'agent_id': agent.id,
                    'position': projectile.position.to_dict(),
                    'direction': projectile.direction.to_dict(),
                    'tick': self.tick
                })
        
        self.game_mode.update(self.agents, dt)
        self._handle_ctf_round_reset()
        
        if self.game_mode.game_over and self.running:
            if self.game_mode.winner in (TEAM_1_ID, TEAM_2_ID):
                if not getattr(self.game_mode, "_winner_counted", False):
                    self.team_wins[self.game_mode.winner] += 1
                    self.game_mode._winner_counted = True

            self.logger.log_event('game_over', {
                'winner': self.game_mode.winner,
                'tick': self.tick,
                'team_wins': self.team_wins
            })
            self.running = False
        
        self.state_history.append(self.get_state())
        
        self.tick += 1
        self.game_time += dt
    
    def update(self, num_steps: int = 1, dt: float = None, force: bool = False):
        """Run ticks by count or dt; force bypasses running/paused checks."""
        if dt is None:
            for _ in range(num_steps):
                if (self.running or force) and (not self.paused or force) and not self.game_mode.game_over:
                    self.step(force=force)
            return


        remaining = dt
        max_substep = DELTA_TIME
        while remaining > 0 and (self.running or force) and (not self.paused or force) and not self.game_mode.game_over:
            chunk = min(max_substep, remaining)
            self.step(chunk, force=force)
            remaining -= chunk

    def _handle_agent_death(self, agent: Agent):
        """Start respawn timer for KOTH or leave agent dead for other modes."""
        agent.velocity = Vector2D(0, 0)
        agent.target_position = None
        agent.target_enemy = None
        enabled, cooldown = self._get_respawn_settings()
        if enabled:
            if agent.respawn_timer is None:
                agent.respawn_timer = max(0.0, float(cooldown))
        else:
            agent.respawn_timer = None

    def _update_respawn_timers(self, dt: float):
        """Tick down respawn timers and bring agents back when ready."""
        enabled, cooldown = self._get_respawn_settings()
        if not enabled:
            return

        for agent in self.agents:
            if agent.alive:
                agent.respawn_timer = None
                continue
            if agent.respawn_timer is None:
                agent.respawn_timer = max(0.0, float(cooldown))
                continue
            agent.respawn_timer = max(0.0, agent.respawn_timer - dt)
            if agent.respawn_timer <= 0.0:
                self._respawn_agent(agent)

    def _get_respawn_settings(self) -> tuple:
        """Return (enabled, cooldown) for modes that support respawn between deaths."""
        mode = self.game_mode
        if isinstance(mode, (KOTHMode, CTFMode)):
            enabled = getattr(mode, 'respawn_enabled', False)
            cooldown = getattr(mode, 'respawn_cooldown', 0) or 0
            return enabled, max(0.0, float(cooldown))
        return False, 0.0

    def _respawn_agent(self, agent: Agent):
        """Respawn an agent at a safe point near its spawn and reset combat stats."""
        safe_x, safe_y = find_safe_spawn(
            (agent.spawn_position.x, agent.spawn_position.y),
            agent.radius,
            [o.rect for o in self.obstacles if not getattr(o, 'destroyed', False)],
            other_agents=[a for a in self.agents if a.id != agent.id and a.alive]
        )
        agent.position = Vector2D(safe_x, safe_y)
        agent.direction = Vector2D(agent.spawn_direction.x, agent.spawn_direction.y)
        agent.velocity = Vector2D(0, 0)
        agent.last_position = Vector2D(agent.position.x, agent.position.y)
        agent.hp = agent.max_hp
        agent.ammo = agent.max_ammo
        agent.is_reloading = False
        agent.reload_timer = 0
        agent.fire_cooldown = 0
        agent.target_position = None
        agent.target_enemy = None
        agent.alive = True
        agent.respawn_timer = None
        agent.last_damage_time = None
        agent.last_damage_direction = None
        self.ai_controllers[agent.id] = AIController(agent)
        self.logger.log_event('agent_respawn', {
            'agent_id': agent.id,
            'team_id': agent.team_id,
            'tick': self.tick
        })

    def get_message_log(self, team_id: Optional[int] = None) -> Dict[str, Any]:
        """Return message history and per-team counts."""
        if not self.communication_network:
            return {'messages': [], 'team_counts': {}}

        if getattr(self.communication_network, 'topology', None) == COMMUNICATION_TYPES['NONE']:
            return {'messages': [], 'team_counts': {}}
        agent_map = {agent.id: agent for agent in self.agents}
        logs = []
        team_counts: Dict[Optional[int], int] = {}

        for entry in self.communication_network.get_message_log():
            sender = agent_map.get(entry['sender_id'])
            sender_team = sender.team_id if sender else None
            team_counts[sender_team] = team_counts.get(sender_team, 0) + 1

            if team_id and sender_team != team_id:
                continue

            recipients = []
            for rid in entry.get('recipients', []):
                rec = agent_map.get(rid)
                recipients.append({
                    'id': rid,
                    'team_id': rec.team_id if rec else None,
                    'role': rec.role if rec else None,
                    'alive': rec.alive if rec else None
                })

            game_time = entry.get('timestamp', 0.0)
            logs.append({
                'sender_id': entry['sender_id'],
                'sender_team': sender_team,
                'game_time': round(game_time, 2),
                'real_time': entry.get('real_timestamp'),
                'message': entry.get('message', {}),
                'recipients': recipients,
                'delivered_count': entry.get('delivered_count', len(recipients)),
                'topology': getattr(self.communication_network, 'topology', None)
            })

        return {
            'messages': logs,
            'team_counts': team_counts
        }
    
    def get_state(self) -> dict:
        """Return full game state for serialization/API."""
        agents_state = []
        for agent in self.agents:

            if agent.hp <= 0:
                agent.alive = False
            agents_state.append(agent.to_dict())

        return {
            'tick': self.tick,
            'game_time': self.game_time,
            'running': self.running,
            'paused': self.paused,
            'agents': agents_state,
            'projectiles': [p.to_dict() for p in self.projectiles if p.active],
            'obstacles': [obs.to_dict() for obs in self.obstacles],
            'game_mode': self.game_mode.get_state(),
            'team_wins': self.team_wins
        }
    
    def _handle_ctf_round_reset(self):
        """Respawn agents and clear transient state when a CTF capture occurs."""
        if not isinstance(self.game_mode, CTFMode):
            return
        if not getattr(self.game_mode, 'round_reset_requested', False):
            return


        self.projectiles = []

        for agent in self.agents:
            if hasattr(agent, 'reset_for_round'):
                agent.reset_for_round()
            else:
                agent.hp = agent.max_hp
                agent.alive = True
                agent.velocity = Vector2D(0, 0)
                agent.respawn_timer = None

        self.ai_controllers = {agent.id: AIController(agent) for agent in self.agents}


        for flag in getattr(self.game_mode, 'flags', {}).values():
            flag.return_home()

        self.game_mode.round_reset_requested = False
    

    def reset_round_only(self):
        """Reset round, keep cumulative wins."""
        self.tick = 0
        self.game_time = 0.0
        self.running = False
        self.paused = False
        self.projectiles = []
        self.obstacles = [Obstacle(**data) for data in self.initial_obstacles_data]
        self.state_history = []
        if hasattr(self.game_mode, "_winner_counted"):
            self.game_mode._winner_counted = False

        for agent in self.agents:
            if hasattr(agent, 'reset_for_round'):
                agent.reset_for_round()
            else:
                agent.hp = agent.max_hp
                agent.ammo = agent.max_ammo
                agent.alive = True
                agent.is_reloading = False
                agent.velocity = Vector2D(0, 0)
            agent.kills = 0
            agent.deaths = 0
            agent.damage_dealt = 0
            agent.damage_taken = 0
            agent.shots_fired = 0
            agent.distance_traveled = 0
            agent.messages_sent = []
            agent.messages_received = []
            agent.respawn_timer = None
            agent.last_damage_time = None
            agent.last_damage_direction = None

        self.game_mode.reset()
        self.logger.clear()

    def reset(self):
        self.team_wins = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.reset_round_only()

    
    def get_replay_data(self) -> List[dict]:
        """Return replay data (state per tick)."""
        return self.state_history
    
    def save_replay(self, filepath: str):
        """Save replay data to JSON file."""
        import json
        with open(filepath, 'w') as f:
            json.dump({
                'replay_data': self.state_history,
                'events': self.logger.get_all_events()
            }, f, indent=2)
    
    def get_logs(self) -> List[dict]:
        """Return all logs."""
        return self.logger.get_all_events()
