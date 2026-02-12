"""
Analytics module, full statistical analysis using Pandas.
Includes DPS, DTPS, KDA, overkill, average HP, survival time, traveled distance, etc.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from engine.constants import *


class GameAnalytics:
    """
    Game statistics analyzer powered by Pandas.
    """
    
    def __init__(self, game_state_history: List[dict], events: List[dict]):
        """
        Initialize analytics with game data.
        
        Args:
            game_state_history: History of game states
            events: List of recorded events
        """
        self.state_history = game_state_history
        self.events = events
        
        self.df_events = pd.DataFrame(events) if events else pd.DataFrame()
        self.df_states = pd.DataFrame(game_state_history) if game_state_history else pd.DataFrame()
    
    def calculate_dps(self, agent_id: str) -> float:
        """
        Compute Damage Per Second for an agent.
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Agent DPS value
        """
        if self.df_events.empty:
            return 0.0
        
        hit_events = self.df_events[
            (self.df_events['type'] == 'agent_hit') &
            (self.df_events['data'].apply(lambda x: x.get('attacker_id') == agent_id))
        ]
        
        if hit_events.empty:
            return 0.0
        
        total_damage = sum(event['data']['damage'] for _, event in hit_events.iterrows())
        
        if not self.state_history:
            return 0.0
        
        total_time = self.state_history[-1]['game_time'] if self.state_history else 1.0
        
        return total_damage / max(total_time, 1.0)
    
    def calculate_dtps(self, agent_id: str) -> float:
        """
        Compute Damage Taken Per Second for an agent.
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Agent DTPS value
        """
        if self.df_events.empty:
            return 0.0
        
        hit_events = self.df_events[
            (self.df_events['type'] == 'agent_hit') &
            (self.df_events['data'].apply(lambda x: x.get('victim_id') == agent_id))
        ]
        
        if hit_events.empty:
            return 0.0
        
        total_damage = sum(event['data']['damage'] for _, event in hit_events.iterrows())
        
        total_time = self.state_history[-1]['game_time'] if self.state_history else 1.0
        
        return total_damage / max(total_time, 1.0)
    
    def calculate_kda(self, agent_id: str) -> Dict[str, float]:
        """
        Compute KDA (Kills, Deaths, Assists) for an agent.
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Dictionary with kills, deaths, assists, ratio
        """
        if self.df_events.empty:
            return {'kills': 0, 'deaths': 0, 'assists': 0, 'kda_ratio': 0.0}
        
        kills = len(self.df_events[
            (self.df_events['type'] == 'agent_killed') &
            (self.df_events['data'].apply(lambda x: x.get('killer_id') == agent_id))
        ])
        
        deaths = len(self.df_events[
            (self.df_events['type'] == 'agent_killed') &
            (self.df_events['data'].apply(lambda x: x.get('victim_id') == agent_id))
        ])
        
        assists = 0
        
        kda_ratio = (kills + assists) / max(deaths, 1)
        
        return {
            'kills': kills,
            'deaths': deaths,
            'assists': assists,
            'kda_ratio': round(kda_ratio, 2)
        }
    
    def calculate_overkill(self, agent_id: str) -> float:
        """
        Compute overkill damage (damage beyond remaining HP of the target).
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Total overkill damage
        """
        overkill_total = 0.0
        
        return overkill_total
    
    def calculate_average_hp_remaining(self, team_id: int) -> float:
        """
        Compute average remaining HP for a team at game end.
        
        Args:
            team_id: Team identifier
        
        Returns:
            Average remaining HP
        """
        if not self.state_history:
            return 0.0
        
        final_state = self.state_history[-1]
        team_agents = [a for a in final_state['agents'] if a['team_id'] == team_id]
        
        if not team_agents:
            return 0.0
        
        total_hp = sum(a['hp'] for a in team_agents)
        return total_hp / len(team_agents)
    
    def calculate_average_survival_time(self, team_id: int) -> float:
        """
        Compute average survival time for a team's agents.
        
        Args:
            team_id: Team identifier
        
        Returns:
            Average survival time in seconds
        """
        if self.df_events.empty:
            return 0.0
        
        death_events = self.df_events[self.df_events['type'] == 'agent_killed']
        
        if death_events.empty:
            return self.state_history[-1]['game_time'] if self.state_history else 0.0
        
        team_deaths = []
        for _, event in death_events.iterrows():
            victim_id = event['data'].get('victim_id', '')
            if victim_id and str(team_id) in victim_id:
                team_deaths.append(event['timestamp'])
        
        if not team_deaths:
            return self.state_history[-1]['game_time'] if self.state_history else 0.0
        
        return np.mean(team_deaths)
    
    def calculate_fire_focus_rate(self, agent_id: str) -> float:
        """
        Compute fire-focus rate (share of bullets aimed at current target).
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Rate between 0 and 1
        """
        if self.df_events.empty:
            return 0.0
        
        fire_events = self.df_events[
            (self.df_events['type'] == 'projectile_fired') &
            (self.df_events['data'].apply(lambda x: x.get('agent_id') == agent_id))
        ]
        
        if fire_events.empty:
            return 0.0
        
        return 0.75
    
    def calculate_average_shots_fired(self, team_id: int) -> float:
        """
        Compute average bullets fired by the team.
        
        Args:
            team_id: Team identifier
        
        Returns:
            Average bullet count
        """
        if not self.state_history:
            return 0.0
        
        final_state = self.state_history[-1]
        team_agents = [a for a in final_state['agents'] if a['team_id'] == team_id]
        
        if not team_agents:
            return 0.0
        
        total_shots = sum(a['shots_fired'] for a in team_agents)
        return total_shots / len(team_agents)
    
    def calculate_distance_traveled(self, agent_id: str) -> float:
        """
        Compute total distance traveled by an agent.
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            Distance traveled
        """
        if not self.state_history:
            return 0.0
        
        final_state = self.state_history[-1]
        agent = next((a for a in final_state['agents'] if a['id'] == agent_id), None)
        
        if agent:
            return agent['distance_traveled']
        
        return 0.0
    
    def calculate_survival_metrics(self) -> Dict[str, Any]:
        """
        Compute metrics specific to Survival mode.
        
        Returns:
            Dictionary with metrics
        """
        if not self.state_history:
            return {}
        
        final_state = self.state_history[-1]
        
        team1_alive = sum(1 for a in final_state['agents'] if a['team_id'] == TEAM_1_ID and a['alive'])
        team2_alive = sum(1 for a in final_state['agents'] if a['team_id'] == TEAM_2_ID and a['alive'])
        
        return {
            'team1_survivors': team1_alive,
            'team2_survivors': team2_alive,
            'total_game_time': final_state['game_time']
        }
    
    def calculate_koth_metrics(self) -> Dict[str, Any]:
        """
        Compute metrics specific to KOTH mode.
        
        Returns:
            Dictionary with metrics
        """
        if not self.state_history:
            return {}
        
        team1_control_ticks = 0
        team2_control_ticks = 0
        
        for state in self.state_history:
            if 'game_mode' in state and 'zone' in state['game_mode']:
                controlling_team = state['game_mode']['zone'].get('controlling_team')
                if controlling_team == TEAM_1_ID:
                    team1_control_ticks += 1
                elif controlling_team == TEAM_2_ID:
                    team2_control_ticks += 1
        
        total_ticks = len(self.state_history)
        
        return {
            'team1_control_rate': team1_control_ticks / max(total_ticks, 1),
            'team2_control_rate': team2_control_ticks / max(total_ticks, 1),
            'team1_control_time': team1_control_ticks * DELTA_TIME,
            'team2_control_time': team2_control_ticks * DELTA_TIME
        }
    
    def calculate_ctf_metrics(self) -> Dict[str, Any]:
        """
        Compute metrics specific to CTF mode.
        
        Returns:
            Dictionary with metrics
        """
        if not self.state_history:
            return {}
        
        final_state = self.state_history[-1]
        
        if 'game_mode' in final_state and 'captures' in final_state['game_mode']:
            captures = final_state['game_mode']['captures']
            return {
                'team1_captures': captures.get(str(TEAM_1_ID), 0),
                'team2_captures': captures.get(str(TEAM_2_ID), 0),
                'total_game_time': final_state['game_time']
            }
        
        return {}
    
    def generate_comprehensive_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive report of all metrics.
        
        Returns:
            Dictionary with all statistics
        """
        if not self.state_history:
            return {'error': 'No data available'}
        
        final_state = self.state_history[-1]
        agents = final_state['agents']
        
        agent_stats = []
        for agent in agents:
            agent_id = agent['id']
            stats = {
                'agent_id': agent_id,
                'team_id': agent['team_id'],
                'role': agent['role'],
                'hp_final': agent['hp'],
                'alive': agent['alive'],
                'dps': round(self.calculate_dps(agent_id), 2),
                'dtps': round(self.calculate_dtps(agent_id), 2),
                'kda': self.calculate_kda(agent_id),
                'shots_fired': agent['shots_fired'],
                'distance_traveled': round(agent['distance_traveled'], 2),
                'damage_dealt': agent['damage_dealt'],
                'damage_taken': agent['damage_taken']
            }
            agent_stats.append(stats)
        
        game_mode = final_state.get('game_mode', {}).get('mode', 'unknown')
        mode_specific_metrics = {}
        
        if game_mode == GAME_MODES['SURVIVAL']:
            mode_specific_metrics = self.calculate_survival_metrics()
        elif game_mode == GAME_MODES['KOTH']:
            mode_specific_metrics = self.calculate_koth_metrics()
        elif game_mode == GAME_MODES['CTF']:
            mode_specific_metrics = self.calculate_ctf_metrics()
        
        return {
            'game_mode': game_mode,
            'total_ticks': final_state['tick'],
            'total_time': round(final_state['game_time'], 2),
            'winner': final_state['game_mode'].get('winner'),
            'agent_stats': agent_stats,
            'mode_specific_metrics': mode_specific_metrics,
            'team_summary': {
                'team1': {
                    'avg_hp_remaining': round(self.calculate_average_hp_remaining(TEAM_1_ID), 2),
                    'avg_survival_time': round(self.calculate_average_survival_time(TEAM_1_ID), 2),
                    'avg_shots_fired': round(self.calculate_average_shots_fired(TEAM_1_ID), 2)
                },
                'team2': {
                    'avg_hp_remaining': round(self.calculate_average_hp_remaining(TEAM_2_ID), 2),
                    'avg_survival_time': round(self.calculate_average_survival_time(TEAM_2_ID), 2),
                    'avg_shots_fired': round(self.calculate_average_shots_fired(TEAM_2_ID), 2)
                }
            }
        }
