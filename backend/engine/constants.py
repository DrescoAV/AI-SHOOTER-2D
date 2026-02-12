"""
Global constants for the top-down 2D shooter.
Define core parameters for physics, combat, AI, and game configuration.
"""

import math

MAP_WIDTH = 1200
MAP_HEIGHT = 800

TICK_RATE = 60
DELTA_TIME = 1.0 / TICK_RATE

AGENT_RADIUS = 15
AGENT_DEFAULT_HP = 100
AGENT_DEFAULT_SPEED = 100
AGENT_DEFAULT_DAMAGE = 20
AGENT_DEFAULT_AMMO = 30
AGENT_DEFAULT_RELOAD_TIME = 2.0
AGENT_DEFAULT_FIRE_COOLDOWN = 0.3
AGENT_LOS_RADIUS = 300
AGENT_LOS_ANGLE = math.pi / 3

PROJECTILE_RADIUS = 6
PROJECTILE_SPEED = 400
PROJECTILE_LIFETIME = 3.0

OBSTACLE_MIN_SIZE = 30
OBSTACLE_MAX_SIZE = 100

TEAM_1_ID = 1
TEAM_2_ID = 2

COMMUNICATION_TYPES = {
    'NONE': 'none',
    'NEIGHBORS': 'neighbors',
    'HUB_LEADER': 'hub_leader',
    'UNLIMITED': 'unlimited'
}

AGENT_ROLES = {
    'LEADER': 'leader',
    'TANK': 'tank',
    'ASSAULT': 'assault',
    'SUPPORT': 'support'
}

GAME_MODES = {
    'SURVIVAL': 'survival',
    'KOTH': 'koth',
    'CTF': 'ctf',
    'TRANSPORT': 'transport'
}

KOTH_ZONE_RADIUS = 100
KOTH_POINTS_PER_TICK = 1
KOTH_WIN_POINTS = 1000
KOTH_MAX_DURATION_SECONDS = 180
KOTH_RESPAWN_COOLDOWN_DEFAULT = 6.0

CTF_RESPAWN_COOLDOWN_DEFAULT = 6.0

CTF_FLAG_RADIUS = 20
CTF_CAPTURE_DISTANCE = 30
CTF_WIN_CAPTURES = 3

MESSAGE_MAX_DISTANCE = 500

INFINITE_AMMO = False
