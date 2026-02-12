"""
Game modes: Survival, KOTH, CTF.
"""

from typing import List, Optional, Dict, Any
from .entities import Agent, Flag, Zone
from .physics import Vector2D
from .constants import *


class GameMode:
    """Base class for all game modes."""
    
    def __init__(self, name: str):
        """Store shared game-mode state and starting values."""
        self.name = name
        self.winner: Optional[int] = None
        self.game_over = False
        self.tick_count = 0
    
    def update(self, agents: List[Agent], dt: float):
        """Update game-mode state."""
        raise NotImplementedError
    
    def check_win_condition(self, agents: List[Agent]) -> Optional[int]:
        """Return winning team id or None."""
        raise NotImplementedError
    
    def get_state(self) -> dict:
        """Return current mode state."""
        raise NotImplementedError
    
    def reset(self):
        """Reset mode state."""
        self.winner = None
        self.game_over = False
        self.tick_count = 0


class SurvivalMode(GameMode):
    """Survival: win by eliminating the other team or on timer tiebreakers."""
    
    def __init__(self, time_limit: Optional[float] = None):
        """Configure survival-specific limits like optional timeouts."""
        super().__init__(GAME_MODES['SURVIVAL'])
        self.initial_team_sizes = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.time_limit = time_limit
        self.elapsed_time = 0.0
        self.resolution: Optional[str] = None
        self.resolution_detail: Optional[str] = None
        self.last_alive_counts = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.last_damage_totals = {TEAM_1_ID: 0, TEAM_2_ID: 0}
    
    def initialize(self, agents: List[Agent]):
        """Initialize with agents."""
        self.initial_team_sizes[TEAM_1_ID] = sum(1 for a in agents if a.team_id == TEAM_1_ID)
        self.initial_team_sizes[TEAM_2_ID] = sum(1 for a in agents if a.team_id == TEAM_2_ID)
    
    def update(self, agents: List[Agent], dt: float):
        """Update survival state and detect winner."""
        if self.game_over:
            return

        self.tick_count += 1
        self.elapsed_time += dt

        self.last_alive_counts = self._alive_counts(agents)
        self.last_damage_totals = self._damage_totals(agents)

        elimination_result = self._evaluate_elimination(self.last_alive_counts)
        if elimination_result is not None:
            self._finalize_result(elimination_result[0], 'elimination', elimination_result[1])
            return

        if self.time_limit is not None and self.elapsed_time >= self.time_limit:
            winner, detail = self._decide_by_time(self.last_alive_counts, self.last_damage_totals)
            self._finalize_result(winner, 'time_limit', detail)
    
    def _alive_counts(self, agents: List[Agent]) -> Dict[int, int]:
        """Return alive counts per team."""
        return {
            TEAM_1_ID: sum(1 for a in agents if a.team_id == TEAM_1_ID and a.alive),
            TEAM_2_ID: sum(1 for a in agents if a.team_id == TEAM_2_ID and a.alive)
        }

    def _damage_totals(self, agents: List[Agent]) -> Dict[int, int]:
        """Return total damage dealt per team."""
        return {
            TEAM_1_ID: int(sum(a.damage_dealt for a in agents if a.team_id == TEAM_1_ID)),
            TEAM_2_ID: int(sum(a.damage_dealt for a in agents if a.team_id == TEAM_2_ID))
        }

    def _evaluate_elimination(self, alive_counts: Dict[int, int]) -> Optional[tuple]:
        """Return (winner, detail) when a team is wiped or both die."""
        if alive_counts[TEAM_1_ID] == 0 and alive_counts[TEAM_2_ID] == 0:
            return (None, 'double_elimination')
        if alive_counts[TEAM_1_ID] == 0:
            return (TEAM_2_ID, 'team_1_eliminated')
        if alive_counts[TEAM_2_ID] == 0:
            return (TEAM_1_ID, 'team_2_eliminated')
        return None

    def _decide_by_time(self, alive_counts: Dict[int, int], damage_totals: Dict[int, int]) -> tuple:
        """
        Decide winner on time limit:
        - More agents alive wins
        - If alive tied, more total damage dealt wins
        - If still tied, declare a tie (winner None)
        """
        if alive_counts[TEAM_1_ID] > alive_counts[TEAM_2_ID]:
            return (TEAM_1_ID, 'alive_count')
        if alive_counts[TEAM_2_ID] > alive_counts[TEAM_1_ID]:
            return (TEAM_2_ID, 'alive_count')

        if damage_totals[TEAM_1_ID] > damage_totals[TEAM_2_ID]:
            return (TEAM_1_ID, 'damage')
        if damage_totals[TEAM_2_ID] > damage_totals[TEAM_1_ID]:
            return (TEAM_2_ID, 'damage')

        return (None, 'damage_tie')

    def _finalize_result(self, winner: Optional[int], resolution: str, detail: Optional[str] = None):
        """Mark the match as finished with the chosen winner/tie."""
        self.winner = winner
        self.resolution = resolution
        self.resolution_detail = detail
        self.game_over = True
    
    def get_state(self) -> dict:
        """Return Survival state."""
        remaining_time = None
        if self.time_limit is not None:
            remaining_time = max(0.0, self.time_limit - self.elapsed_time)
        return {
            'mode': self.name,
            'winner': self.winner,
            'game_over': self.game_over,
            'tick_count': self.tick_count,
            'time_limit': self.time_limit,
            'elapsed_time': self.elapsed_time,
            'remaining_time': remaining_time,
            'resolution': self.resolution,
            'resolution_detail': self.resolution_detail,
            'alive_counts': self.last_alive_counts,
            'damage_totals': self.last_damage_totals
        }

    def reset(self):
        """Reset Survival-specific state."""
        super().reset()
        self.elapsed_time = 0.0
        self.resolution = None
        self.resolution_detail = None
        self.last_alive_counts = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.last_damage_totals = {TEAM_1_ID: 0, TEAM_2_ID: 0}


class KOTHMode(GameMode):
    """King of the Hill: control zone to accumulate points."""
    
    def __init__(self, zone_center: Vector2D, zone_radius: float = KOTH_ZONE_RADIUS,
                 respawn_cooldown: float = KOTH_RESPAWN_COOLDOWN_DEFAULT):
        """Set up KOTH with a hill center, point rules, and respawn settings."""
        super().__init__(GAME_MODES['KOTH'])
        self.zone = Zone(zone_center, zone_radius)
        self.team_points = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.win_points = KOTH_WIN_POINTS
        self.points_per_tick = KOTH_POINTS_PER_TICK
        self.elapsed_time = 0.0
        self.max_duration = KOTH_MAX_DURATION_SECONDS
        self.respawn_cooldown = max(0.0, float(respawn_cooldown or 0))
        self.respawn_enabled = self.respawn_cooldown > 0
    
    def update(self, agents: List[Agent], dt: float):
        """Update KOTH points and winner."""
        self.tick_count += 1
        self.elapsed_time += dt
        
        self.zone.update_control(agents)
        
        if self.zone.controlling_team is not None:
            teams_in_zone = self.zone.teams_present(agents)
            if len(teams_in_zone) == 1:
                team = teams_in_zone[0]
                self.team_points[team] += self.points_per_tick
        
        winner = self.check_win_condition(agents)
        if winner is not None:
            self.winner = winner
            self.game_over = True


        if not self.game_over and not self.respawn_enabled:
            team1_alive = sum(1 for a in agents if a.team_id == TEAM_1_ID and a.alive)
            team2_alive = sum(1 for a in agents if a.team_id == TEAM_2_ID and a.alive)
            if team1_alive == 0 or team2_alive == 0:
                self._decide_winner_by_points()
                self.game_over = True


        if not self.game_over and self.elapsed_time >= self.max_duration:
            self._decide_winner_by_points()
            self.game_over = True
    
    def check_win_condition(self, agents: List[Agent]) -> Optional[int]:
        """Check if a team reached target points (survival does not grant win here)."""
        if self.team_points[TEAM_1_ID] >= self.win_points:
            return TEAM_1_ID
        elif self.team_points[TEAM_2_ID] >= self.win_points:
            return TEAM_2_ID
        return None

    def _decide_winner_by_points(self):
        """Set winner based on points (or None on tie)."""
        if self.team_points[TEAM_1_ID] > self.team_points[TEAM_2_ID]:
            self.winner = TEAM_1_ID
        elif self.team_points[TEAM_2_ID] > self.team_points[TEAM_1_ID]:
            self.winner = TEAM_2_ID
        else:
            self.winner = None
    
    def get_state(self) -> dict:
        """Return KOTH state."""
        return {
            'mode': self.name,
            'winner': self.winner,
            'game_over': self.game_over,
            'tick_count': self.tick_count,
            'zone': self.zone.to_dict(),
            'team_points': self.team_points,
            'win_points': self.win_points,
            'elapsed_time': self.elapsed_time,
            'max_duration': self.max_duration,
            'respawn_cooldown': self.respawn_cooldown,
            'respawn_enabled': self.respawn_enabled
        }
    
    def reset(self):
        """Reset KOTH points and state."""
        super().reset()
        self.team_points = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.elapsed_time = 0.0
        if hasattr(self, 'zone'):
            self.zone.controlling_team = None
            self.zone.control_percentage = {TEAM_1_ID: 0, TEAM_2_ID: 0}


class CTFMode(GameMode):
    """Capture the Flag mode."""
    
    def __init__(self, team1_base: Vector2D, team2_base: Vector2D,
                 respawn_cooldown: float = CTF_RESPAWN_COOLDOWN_DEFAULT):
        """Prepare flags, bases, and capture tracking for CTF rounds."""
        super().__init__(GAME_MODES['CTF'])
        self.flags = {
            TEAM_1_ID: Flag(TEAM_1_ID, team1_base),
            TEAM_2_ID: Flag(TEAM_2_ID, team2_base)
        }
        self.bases = {
            TEAM_1_ID: team1_base,
            TEAM_2_ID: team2_base
        }
        self.captures = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.win_captures = CTF_WIN_CAPTURES
        self.last_capture_team: Optional[int] = None
        self.last_capture_tick: Optional[int] = None
        self.round_reset_requested = False
        self.respawn_cooldown = max(0.0, float(respawn_cooldown or 0))
        self.respawn_enabled = self.respawn_cooldown > 0
    
    def update(self, agents: List[Agent], dt: float):
        """Update flags, captures, and winner."""
        self.tick_count += 1
        
        for flag in self.flags.values():
            flag.update()
        
        for agent in agents:
            if not agent.alive:
                continue
            
            enemy_team = TEAM_2_ID if agent.team_id == TEAM_1_ID else TEAM_1_ID
            enemy_flag = self.flags[enemy_team]
            own_flag = self.flags[agent.team_id]
            
            if enemy_flag.carrier is None and not enemy_flag.at_home:
                distance_to_flag = agent.position.distance_to(enemy_flag.position)
                if distance_to_flag <= CTF_CAPTURE_DISTANCE:
                    enemy_flag.pick_up(agent)
            
            elif enemy_flag.carrier is None and enemy_flag.at_home:
                distance_to_flag = agent.position.distance_to(enemy_flag.position)
                if distance_to_flag <= CTF_CAPTURE_DISTANCE:
                    enemy_flag.pick_up(agent)


            if own_flag.carrier is None and not own_flag.at_home:
                distance_to_own_flag = agent.position.distance_to(own_flag.position)
                if distance_to_own_flag <= CTF_CAPTURE_DISTANCE:
                    own_flag.return_home()
            
            if enemy_flag.carrier and enemy_flag.carrier.id == agent.id:
                own_base = self.bases[agent.team_id]
                distance_to_base = agent.position.distance_to(own_base)
                if distance_to_base <= CTF_CAPTURE_DISTANCE and own_flag.at_home:
                    self._handle_capture(agent.team_id)
        
        for agent in agents:
            if not agent.alive:
                for flag in self.flags.values():
                    if flag.carrier and flag.carrier.id == agent.id:
                        flag.drop()
        
        winner = self.check_win_condition(agents)
        if winner is not None:
            self.winner = winner
            self.game_over = True


        for flag in self.flags.values():
            if flag.carrier and not flag.carrier.alive:
                flag.drop()

    def _handle_capture(self, scoring_team: int):
        """Record a capture and request a round reset."""
        self.captures[scoring_team] += 1
        self.last_capture_team = scoring_team
        self.last_capture_tick = self.tick_count
        self.round_reset_requested = True
        for flag in self.flags.values():
            flag.return_home()
    
    def check_win_condition(self, agents: List[Agent]) -> Optional[int]:
        """Return winner when capture target reached."""
        if self.captures[TEAM_1_ID] >= self.win_captures:
            return TEAM_1_ID
        elif self.captures[TEAM_2_ID] >= self.win_captures:
            return TEAM_2_ID
        return None
    
    def get_state(self) -> dict:
        """Return CTF state."""
        return {
            'mode': self.name,
            'winner': self.winner,
            'game_over': self.game_over,
            'tick_count': self.tick_count,
            'flags': {team_id: flag.to_dict() for team_id, flag in self.flags.items()},
            'captures': self.captures,
            'win_captures': self.win_captures,
            'last_capture_team': self.last_capture_team,
            'last_capture_tick': self.last_capture_tick,
            'round_reset_pending': self.round_reset_requested,
            'respawn_cooldown': self.respawn_cooldown,
            'respawn_enabled': self.respawn_enabled
        }
    
    def reset(self):
        """Reset CTF captures and flags."""
        super().reset()
        self.captures = {TEAM_1_ID: 0, TEAM_2_ID: 0}
        self.last_capture_team = None
        self.last_capture_tick = None
        self.round_reset_requested = False
        for flag in self.flags.values():
            flag.return_home()
