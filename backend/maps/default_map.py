"""
Default Map module, generates the predefined obstacle map.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from engine.physics import Vector2D, clamp_position_to_bounds
from engine.entities import Obstacle, Agent, find_safe_spawn
from engine.constants import *
from typing import List, Tuple


def _spawn_teams(obstacles: List[Obstacle],
                 team1_positions: List[Vector2D],
                 team2_positions: List[Vector2D]) -> List[Agent]:
    """Spawn teams using safe positions around existing obstacles."""
    agents: List[Agent] = []
    team_roles = [
        AGENT_ROLES['LEADER'],
        AGENT_ROLES['TANK'],
        AGENT_ROLES['ASSAULT'],
        AGENT_ROLES['SUPPORT']
    ]

    def _spawn(team_positions: List[Vector2D], team_id: int):
        """Drop one team at the requested spawn positions with role variety."""
        for pos, role in zip(team_positions, team_roles):
            raw = (pos.x, pos.y)
            safe_x, safe_y = find_safe_spawn(
                raw,
                AGENT_RADIUS,
                [o.rect for o in obstacles],
                other_agents=agents
            )
            agents.append(Agent(Vector2D(safe_x, safe_y), team_id, role))

    _spawn(team1_positions, TEAM_1_ID)
    _spawn(team2_positions, TEAM_2_ID)
    return agents


def create_default_map() -> Tuple[List[Obstacle], List[Agent]]:
    """
    Create the default map with obstacles and agent spawn positions.
    
    Returns:
        Tuple of (obstacles, agents)
    """
    obstacles = []
    
    obstacles.append(Obstacle(400, 300, 100, 80, destructible=False))
    obstacles.append(Obstacle(700, 300, 100, 80, destructible=False))
    
    obstacles.append(Obstacle(200, 500, 80, 60, destructible=True, hp=80))
    obstacles.append(Obstacle(920, 500, 80, 60, destructible=True, hp=80))
    
    obstacles.append(Obstacle(550, 150, 100, 40, destructible=True, hp=60))
    obstacles.append(Obstacle(550, 610, 100, 40, destructible=True, hp=60))
    
    obstacles.append(Obstacle(100, 100, 60, 200, destructible=False))
    obstacles.append(Obstacle(1040, 100, 60, 200, destructible=False))
    
    obstacles.append(Obstacle(100, 500, 60, 200, destructible=False))
    obstacles.append(Obstacle(1040, 500, 60, 200, destructible=False))
    
    obstacles.append(Obstacle(350, 600, 50, 50, destructible=True, hp=50))
    obstacles.append(Obstacle(800, 600, 50, 50, destructible=True, hp=50))
    obstacles.append(Obstacle(350, 150, 50, 50, destructible=True, hp=50))
    obstacles.append(Obstacle(800, 150, 50, 50, destructible=True, hp=50))
    
    team1_positions = [
        Vector2D(150, 400),
        Vector2D(200, 300),
        Vector2D(200, 500),
        Vector2D(250, 400)
    ]

    team2_positions = [
        Vector2D(1050, 400),
        Vector2D(1000, 300),
        Vector2D(1000, 500),
        Vector2D(950, 400)
    ]

    agents = _spawn_teams(obstacles, team1_positions, team2_positions)
    return obstacles, agents


def create_lanes_map() -> Tuple[List[Obstacle], List[Agent]]:
    """Map with two horizontal choke points and reinforced corners."""
    obstacles = [
        Obstacle(250, 260, 700, 40, destructible=False),
        Obstacle(250, 500, 700, 40, destructible=False),
        Obstacle(500, 360, 80, 80, destructible=True, hp=90),
        Obstacle(620, 360, 80, 80, destructible=True, hp=90),
        Obstacle(80, 180, 90, 120, destructible=False),
        Obstacle(80, 480, 90, 120, destructible=False),
        Obstacle(1030, 180, 90, 120, destructible=False),
        Obstacle(1030, 480, 90, 120, destructible=False),
    ]

    team1_positions = [
        Vector2D(190, 150),
        Vector2D(220, 320),
        Vector2D(220, 620),
        Vector2D(260, 460)
    ]

    team2_positions = [
        Vector2D(1010, 150),
        Vector2D(980, 320),
        Vector2D(980, 620),
        Vector2D(940, 460)
    ]

    agents = _spawn_teams(obstacles, team1_positions, team2_positions)
    return obstacles, agents


def create_crossroads_map() -> Tuple[List[Obstacle], List[Agent]]:
    """Cross-shaped center with mixed cover around it."""
    obstacles = [
        Obstacle(540, 340, 120, 120, destructible=False),
        Obstacle(540, 120, 120, 120, destructible=False),
        Obstacle(540, 560, 120, 120, destructible=False),
        Obstacle(320, 340, 120, 120, destructible=False),
        Obstacle(760, 340, 120, 120, destructible=False),
        Obstacle(260, 200, 60, 100, destructible=True, hp=70),
        Obstacle(880, 200, 60, 100, destructible=True, hp=70),
        Obstacle(260, 500, 60, 100, destructible=True, hp=70),
        Obstacle(880, 500, 60, 100, destructible=True, hp=70),
    ]

    team1_positions = [
        Vector2D(150, 380),
        Vector2D(200, 270),
        Vector2D(200, 520),
        Vector2D(280, 420)
    ]

    team2_positions = [
        Vector2D(1050, 380),
        Vector2D(1000, 270),
        Vector2D(1000, 520),
        Vector2D(920, 420)
    ]

    agents = _spawn_teams(obstacles, team1_positions, team2_positions)
    return obstacles, agents


def create_diagonal_map() -> Tuple[List[Obstacle], List[Agent]]:
    """Alternating diagonal bands that still leave wide flanks open."""
    obstacles = [
        Obstacle(140, 180, 140, 50, destructible=True, hp=70),
        Obstacle(340, 320, 140, 50, destructible=False),
        Obstacle(540, 460, 140, 50, destructible=True, hp=70),
        Obstacle(740, 600, 140, 50, destructible=False),
        Obstacle(920, 180, 140, 50, destructible=True, hp=70),
        Obstacle(720, 320, 140, 50, destructible=False),
        Obstacle(520, 460, 140, 50, destructible=True, hp=70),
        Obstacle(320, 600, 140, 50, destructible=False),
        Obstacle(560, 300, 80, 80, destructible=True, hp=90),
        Obstacle(560, 540, 80, 80, destructible=True, hp=90),
    ]

    team1_positions = [
        Vector2D(170, 360),
        Vector2D(200, 260),
        Vector2D(200, 520),
        Vector2D(260, 440)
    ]

    team2_positions = [
        Vector2D(1030, 360),
        Vector2D(1000, 260),
        Vector2D(1000, 520),
        Vector2D(940, 440)
    ]

    agents = _spawn_teams(obstacles, team1_positions, team2_positions)
    return obstacles, agents


def create_custom_map(config: dict) -> Tuple[List[Obstacle], List[Agent]]:
    """
    Create a map from custom config (obstacles + agent spawns).
    Expected keys:
      custom_map: {
        obstacles: [{x, y, width, height, destructible?, hp?}],
        agents: [{team_id, role, x, y}]
      }
    """
    custom = config.get('custom_map') or {}
    obstacles = []
    agents: List[Agent] = []

    for od in custom.get('obstacles', []):
        try:
            obstacles.append(Obstacle(
                od.get('x', 0),
                od.get('y', 0),
                od.get('width', 50),
                od.get('height', 50),
                destructible=bool(od.get('destructible', False)),
                hp=od.get('hp', 100)
            ))
        except Exception:
            continue

    for ad in custom.get('agents', []):
        try:
            if isinstance(ad.get('position'), dict):
                pos_data = ad.get('position')
                pos = Vector2D(pos_data.get('x', 0), pos_data.get('y', 0))
            else:
                pos = Vector2D(ad.get('x', 0), ad.get('y', 0))
            clamped = clamp_position_to_bounds(pos, MAP_WIDTH, MAP_HEIGHT, AGENT_RADIUS)
            agent = Agent(Vector2D(clamped.x, clamped.y), int(ad.get('team_id', TEAM_1_ID)), ad.get('role', AGENT_ROLES['ASSAULT']))
            agents.append(agent)
        except Exception:
            continue


    if not agents:
        _, agents = create_default_map()

    return obstacles, agents


MAP_PRESETS = {
    'default': create_default_map,
    'lanes': create_lanes_map,
    'crossroads': create_crossroads_map,
    'diagonal': create_diagonal_map,
}


def create_map_by_name(name: str) -> Tuple[List[Obstacle], List[Agent]]:
    """
    Return the requested map or the default mapping if the name is missing.
    """
    key = (name or 'default').lower()
    builder = MAP_PRESETS.get(key, create_default_map)
    return builder()


def get_team_bases() -> Tuple[Vector2D, Vector2D]:
    """
    Return base positions for both teams (for CTF).
    
    Returns:
        Tuple of (team 1 base, team 2 base)
    """
    return Vector2D(150, 400), Vector2D(1050, 400)


def get_koth_zone_center() -> Vector2D:
    """
    Return the center of the KOTH zone.
    
    Returns:
        Zone center as a Vector2D
    """
    return Vector2D(MAP_WIDTH / 2, MAP_HEIGHT / 2)
