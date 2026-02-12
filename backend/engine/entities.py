"""
Entities module: Agent (AI, combat, comms), Projectile, Obstacle, Flag, Zone.
"""

import time
import math
import random
from typing import List, Optional, Dict, Any
from .physics import Vector2D, Rectangle, circle_circle_collision, circle_rectangle_collision, clamp_position_to_bounds
from .constants import *
from .physics import circle_rectangle_collision, circle_circle_collision

def find_safe_spawn(position, radius, obstacles, other_agents=None, max_attempts=36, step=12):
    """
    Find a safe spawn position starting from `position`.
    Accepts `obstacles` as Rectangle list, Obstacle (with .rect), or tuple/list (x, y, w, h).
    other_agents is a list of Agent.
    """
    ox, oy = position

    def _rect_to_rectangle(r):
        """Normalize rectangles, obstacle objects, or raw tuples into Rectangle."""
        if hasattr(r, 'x') and hasattr(r, 'width'):
            return r
        if hasattr(r, 'rect'):
            return r.rect
        if isinstance(r, (tuple, list)) and len(r) >= 4:
            return Rectangle(r[0], r[1], r[2], r[3])
        raise TypeError("Unsupported rect type in find_safe_spawn")

    def is_free(px, py):
        """Return True when the location is clear of obstacles and other agents."""
        circle_pos = Vector2D(px, py)

        for rect in obstacles:
            rect_obj = _rect_to_rectangle(rect)
            if circle_rectangle_collision(circle_pos, radius, rect_obj):
                return False

        if other_agents:
            for a in other_agents:
                if circle_circle_collision(circle_pos, radius, a.position, a.radius):
                    return False
        return True

    if is_free(ox, oy):
        return (ox, oy)


    attempts = 0
    layer = 1
    while attempts < max_attempts:
        samples = min(12, max_attempts - attempts)
        for i in range(samples):
            angle = (2 * math.pi) * (i / samples) + (layer * 0.37)
            dist = step * layer
            px = ox + math.cos(angle) * dist
            py = oy + math.sin(angle) * dist
            if is_free(px, py):
                return (px, py)
            attempts += 1
            if attempts >= max_attempts:
                break
        layer += 1

    return (ox, oy)

class Obstacle:
    """Rectangle obstacle (destructible or static)."""
    
    _id_counter = 0
    
    def __init__(self, x: float, y: float, width: float, height: float,
                 destructible: bool = False, hp: float = 100):
        """Create an obstacle and assign it a unique identifier."""
        self.id = f"obstacle_{Obstacle._id_counter}"
        Obstacle._id_counter += 1
        
        self.rect = Rectangle(x, y, width, height)
        self.destructible = destructible
        self.max_hp = hp if destructible else float('inf')
        self.hp = self.max_hp
        self.destroyed = False
    
    def take_damage(self, damage: float) -> bool:
        """Apply damage; return True if destroyed."""
        if not self.destructible or self.destroyed:
            return False
        
        self.hp -= damage
        if self.hp <= 0:
            self.destroyed = True
            return True
        return False
    
    def to_dict(self) -> dict:
        """Serialize obstacle for API."""
        def _serialize(value):
            """Turn Python values into JSON-friendly ones for obstacles."""
            if isinstance(value, float) and math.isinf(value):
                return 'Infinity'
            return value

        return {
            'id': self.id,
            'x': self.rect.x,
            'y': self.rect.y,
            'width': self.rect.width,
            'height': self.rect.height,
            'destructible': self.destructible,
            'hp': _serialize(self.hp),
            'max_hp': _serialize(self.max_hp),
            'destroyed': self.destroyed
        }

class Projectile:
    """Projectile fired by an agent; moves straight until lifetime/impact."""
    
    _id_counter = 0
    
    def __init__(self, position: Vector2D, direction: Vector2D, 
                 damage: float, owner_id: str, team_id: int):
        """Spawn a new projectile moving in the given direction."""
        self.id = f"projectile_{Projectile._id_counter}"
        Projectile._id_counter += 1
        
        self.position = position
        self.prev_position = Vector2D(position.x, position.y)
        self.direction = direction.normalize()
        self.velocity = self.direction * PROJECTILE_SPEED
        self.damage = damage
        self.owner_id = owner_id
        self.team_id = team_id
        self.radius = PROJECTILE_RADIUS
        self.lifetime = PROJECTILE_LIFETIME
        self.age = 0
        self.active = True
    
    def update(self, dt: float):
        """Advance projectile position and lifetime."""
        if not self.active:
            return
        
        self.prev_position = Vector2D(self.position.x, self.position.y)
        self.position = self.position + self.velocity * dt
        self.age += dt
        
        if self.age >= self.lifetime:
            self.active = False
    
    def to_dict(self) -> dict:
        """Serialize projectile for the API."""
        return {
            'id': self.id,
            'position': self.position.to_dict(),
            'direction': self.direction.to_dict(),
            'damage': self.damage,
            'owner_id': self.owner_id,
            'team_id': self.team_id,
            'active': self.active
        }


class Agent:
    """AI-controlled agent: movement, combat, LOS, comms, and role behavior."""
    
    _id_counter = 0
    
    def __init__(self, position: Vector2D, team_id: int, role: str = AGENT_ROLES['ASSAULT']):
        """Initialize an agent with role-tuned stats and spawn orientation."""
        self.id = f"agent_{team_id}_{Agent._id_counter}"
        Agent._id_counter += 1
        
        self.position = position
        self.team_id = team_id
        self.role = role
        
        self.max_hp = self._get_role_attribute('hp', AGENT_DEFAULT_HP)
        self.hp = self.max_hp
        self.speed = self._get_role_attribute('speed', AGENT_DEFAULT_SPEED)
        self.damage = self._get_role_attribute('damage', AGENT_DEFAULT_DAMAGE)
        self.max_ammo = self._get_role_attribute('ammo', AGENT_DEFAULT_AMMO)
        self.ammo = self.max_ammo
        self.reload_time = AGENT_DEFAULT_RELOAD_TIME
        self.fire_cooldown_max = AGENT_DEFAULT_FIRE_COOLDOWN
        self.los_radius = AGENT_LOS_RADIUS
        self.los_angle = AGENT_LOS_ANGLE
        
        self.radius = AGENT_RADIUS

        if team_id == TEAM_2_ID:
            self.direction = Vector2D(-1, 0)
        else:
            self.direction = Vector2D(1, 0)
        self.velocity = Vector2D(0, 0)
        self.spawn_position = Vector2D(position.x, position.y)
        self.spawn_direction = Vector2D(self.direction.x, self.direction.y)
        
        self.fire_cooldown = 0
        self.reload_timer = 0
        self.is_reloading = False
        self.alive = True
        
        self.target_position: Optional[Vector2D] = None
        self.target_enemy: Optional['Agent'] = None
        
        self.kills = 0
        self.deaths = 0
        self.damage_dealt = 0
        self.damage_taken = 0
        self.shots_fired = 0
        self.distance_traveled = 0
        self.last_position = position
        
        self.messages_sent = []
        self.messages_received = []
        self.respawn_timer: Optional[float] = None
        self.last_damage_time: Optional[float] = None
        self.last_damage_direction: Optional[Vector2D] = None
        self.last_fire_time: Optional[float] = None

    def reset_for_round(self):
        """Restore combat readiness and return to spawn for a new round."""
        self.hp = self.max_hp
        self.alive = True
        self.is_reloading = False
        self.reload_timer = 0
        self.fire_cooldown = 0
        self.ammo = self.max_ammo
        self.velocity = Vector2D(0, 0)
        self.target_position = None
        self.target_enemy = None
        self.position = Vector2D(self.spawn_position.x, self.spawn_position.y)
        self.direction = Vector2D(self.spawn_direction.x, self.spawn_direction.y)
        self.last_position = Vector2D(self.position.x, self.position.y)
        self.respawn_timer = None
        self.last_damage_time = None
        self.last_damage_direction = None
        self.last_fire_time = None
    
    def _get_role_attribute(self, attribute: str, default: float) -> float:
        """Return attribute value using role modifiers."""
        role_modifiers = {
            AGENT_ROLES['LEADER']: {'hp': 120, 'speed': 110, 'damage': 25, 'ammo': 35},
            AGENT_ROLES['TANK']: {'hp': 150, 'speed': 80, 'damage': 15, 'ammo': 40},
            AGENT_ROLES['ASSAULT']: {'hp': 100, 'speed': 120, 'damage': 30, 'ammo': 25},
            AGENT_ROLES['SUPPORT']: {'hp': 90, 'speed': 100, 'damage': 18, 'ammo': 50}
        }
        
        if self.role in role_modifiers and attribute in role_modifiers[self.role]:
            return role_modifiers[self.role][attribute]
        return default
    
    def update(self, dt: float):
        """Update timers, reload, position, and traveled distance."""
        if not self.alive:
            return
        
        if self.fire_cooldown > 0:
            self.fire_cooldown -= dt
        
        if self.is_reloading:
            self.reload_timer -= dt
            if self.reload_timer <= 0:
                self.is_reloading = False
                self.ammo = self.max_ammo
        
        old_pos = Vector2D(self.position.x, self.position.y)
        self.position = self.position + self.velocity * dt

        self.position = clamp_position_to_bounds(self.position, MAP_WIDTH, MAP_HEIGHT, self.radius)
        distance_moved = old_pos.distance_to(self.position)
        self.distance_traveled += distance_moved
    
    def move_towards(self, target: Vector2D, dt: float, min_speed_factor: float = 0.0):
        """Move toward a target position."""
        if not self.alive:
            return
        
        direction_to_target = target - self.position
        distance = direction_to_target.magnitude()
        
        if distance > 1:
            desired_dir = direction_to_target.normalize()

            self.rotate_towards(desired_dir, dt, turn_rate=math.radians(240))

            speed_factor = min(1.0, distance / 120.0)
            if min_speed_factor > 0:
                speed_factor = max(min_speed_factor, speed_factor)
            self.velocity = self.direction * (self.speed * speed_factor)
        else:
            self.velocity = Vector2D(0, 0)
            self.target_position = None

    def rotate_towards(self, desired_dir: Vector2D, dt: float, turn_rate: float = math.radians(360)):
        """Rotate the agent direction toward a target vector with a maximum rate (rad/s)."""
        if desired_dir.magnitude() == 0:
            return
        desired = desired_dir.normalize()
        current = self.direction.normalize()

        blend = min(1.0, turn_rate * dt)
        new_dir = (current * (1 - blend)) + (desired * blend)
        if new_dir.magnitude() > 0:
            self.direction = new_dir.normalize()
    
    def stop(self):
        """Stop movement."""
        self.velocity = Vector2D(0, 0)
    
    def can_see(self, target_pos: Vector2D, obstacles: List[Obstacle]) -> bool:
        """True if target is inside cone and not blocked by obstacles."""
        from .physics import point_in_cone, line_rectangle_intersection
        
        if not point_in_cone(target_pos, self.position, self.direction, 
                            self.los_angle, self.los_radius):
            return False
        
        for obstacle in obstacles:
            if obstacle.destroyed:
                continue

            inflated = Rectangle(obstacle.rect.x - 3, obstacle.rect.y - 3,
                                 obstacle.rect.width + 6, obstacle.rect.height + 6)
            if line_rectangle_intersection(self.position, target_pos, inflated):
                return False
        
        return True
    
    def fire(self) -> Optional[Projectile]:
        """Fire a projectile if allowed; return it or None."""
        if not self.alive or self.fire_cooldown > 0:
            return None

        if not INFINITE_AMMO:
            if self.ammo <= 0:

                self.start_reload()
                return None

            if self.is_reloading:
                return None
        

        spawn_dir = self.direction if self.direction.magnitude() > 0 else Vector2D(1, 0)
        muzzle_offset = spawn_dir.normalize() * (self.radius * 0.4 + PROJECTILE_RADIUS)
        projectile = Projectile(
            Vector2D(self.position.x + muzzle_offset.x, self.position.y + muzzle_offset.y),
            spawn_dir,
            self.damage,
            self.id,
            self.team_id
        )
        
        if not INFINITE_AMMO:
            self.ammo -= 1
        self.fire_cooldown = self.fire_cooldown_max
        self.shots_fired += 1
        
        if self.ammo == 0:
            self.start_reload()
        
        return projectile
    
    def start_reload(self):
        """Begin reload if not already reloading and not full ammo."""
        if not self.is_reloading and self.ammo < self.max_ammo:
            self.is_reloading = True
            self.reload_timer = self.reload_time
    
    def take_damage(self, damage: float, attacker_id: str) -> bool:
        """Apply damage; return True if the agent died."""
        if not self.alive:
            return False
        
        self.hp -= damage
        self.damage_taken += damage
        
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.deaths += 1
            return True
        
        return False

    def record_damage(self, direction: Optional[Vector2D], game_time: float):
        """Store the last known incoming damage direction and time."""
        if direction and direction.magnitude() > 0:
            self.last_damage_direction = direction.normalize()
        else:
            self.last_damage_direction = None
        self.last_damage_time = game_time
    
    def send_message(self, message: dict):
        """Record a sent message (metadata is added externally)."""
        message['sender_id'] = self.id
        message['timestamp'] = time.time()
        self.messages_sent.append(message)
    
    def receive_message(self, message: dict):
        """Record a received message."""
        self.messages_received.append(message)
    
    def to_dict(self) -> dict:
        """Serialize agent for API."""
        return {
            'id': self.id,
            'team_id': self.team_id,
            'role': self.role,
            'position': self.position.to_dict(),
            'direction': self.direction.to_dict(),
            'velocity': self.velocity.to_dict(),
            'hp': self.hp,
            'max_hp': self.max_hp,
            'ammo': self.ammo,
            'max_ammo': self.max_ammo,
            'speed': self.speed,
            'damage': self.damage,
            'reload_time': self.reload_time,
            'fire_cooldown': self.fire_cooldown_max,
            'los_radius': self.los_radius,
            'los_angle': self.los_angle,
            'is_reloading': self.is_reloading,
            'alive': self.alive,
            'kills': self.kills,
            'deaths': self.deaths,
            'damage_dealt': self.damage_dealt,
            'damage_taken': self.damage_taken,
            'shots_fired': self.shots_fired,
            'distance_traveled': self.distance_traveled,
            'respawn_timer': self.respawn_timer
        }


class Flag:
    """Flag entity for CTF mode."""
    
    def __init__(self, team_id: int, home_position: Vector2D):
        """Place a team flag at its home position."""
        self.team_id = team_id
        self.home_position = home_position
        self.position = Vector2D(home_position.x, home_position.y)
        self.carrier: Optional[Agent] = None
        self.at_home = True
        self.radius = CTF_FLAG_RADIUS
    
    def pick_up(self, agent: Agent):
        """Pick up the flag if agent is enemy."""
        if agent.team_id != self.team_id:
            self.carrier = agent
            self.at_home = False
    
    def drop(self):
        """Drop the flag at carrier location."""
        if self.carrier:
            self.position = Vector2D(self.carrier.position.x, self.carrier.position.y)
            self.carrier = None
    
    def return_home(self):
        """Return the flag to its home base."""
        self.position = Vector2D(self.home_position.x, self.home_position.y)
        self.carrier = None
        self.at_home = True
    
    def update(self):
        """Follow carrier if alive; drop otherwise."""
        if self.carrier and self.carrier.alive:
            self.position = Vector2D(self.carrier.position.x, self.carrier.position.y)
        elif self.carrier and not self.carrier.alive:
            self.drop()
    
    def to_dict(self) -> dict:
        """Serialize flag for API."""
        return {
            'team_id': self.team_id,
            'position': self.position.to_dict(),
            'home_position': self.home_position.to_dict(),
            'carrier_id': self.carrier.id if self.carrier else None,
            'at_home': self.at_home,
            'radius': self.radius
        }


class Zone:
    """Control zone for KOTH mode."""
    
    def __init__(self, center: Vector2D, radius: float):
        """Create a control zone with neutral ownership."""
        self.center = center
        self.radius = radius
        self.controlling_team: Optional[int] = None
        self.control_percentage = {TEAM_1_ID: 0, TEAM_2_ID: 0}
    
    def update_control(self, agents: List[Agent]):
        """Update controlling team based on agents present."""
        team_counts = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        
        for agent in agents:
            if not agent.alive:
                continue
            
            distance = agent.position.distance_to(self.center)
            if distance <= self.radius:
                team_counts[agent.team_id] += 1
        
        if team_counts[TEAM_1_ID] > team_counts[TEAM_2_ID]:
            self.controlling_team = TEAM_1_ID
        elif team_counts[TEAM_2_ID] > team_counts[TEAM_1_ID]:
            self.controlling_team = TEAM_2_ID
        else:
            self.controlling_team = None
    
    def to_dict(self) -> dict:
        """Serialize zone for API."""
        return {
            'center': self.center.to_dict(),
            'radius': self.radius,
            'controlling_team': self.controlling_team
        }

    def teams_present(self, agents: List[Agent]) -> list[int]:
        """Return list of team_ids currently in the zone (alive agents only)."""
        present = set()
        for agent in agents:
            if agent.alive and agent.position.distance_to(self.center) <= self.radius:
                present.add(agent.team_id)
        return list(present)

