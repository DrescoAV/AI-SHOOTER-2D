import random

from engine.ai_strategy import AIController
from engine.communication import CommunicationNetwork
from engine.constants import (
    AGENT_ROLES,
    DELTA_TIME,
    MAP_HEIGHT,
    MAP_WIDTH,
    PROJECTILE_SPEED,
    TEAM_1_ID,
    TEAM_2_ID
)
from engine.entities import Agent, Obstacle, Projectile
from engine.game_engine import GameEngine
from engine.game_modes import CTFMode, KOTHMode, SurvivalMode
from engine.physics import Vector2D, circle_rectangle_collision
from maps.default_map import create_map_by_name, get_koth_zone_center, get_team_bases


def _reset_entity_counters():
    Agent._id_counter = 0
    Obstacle._id_counter = 0
    Projectile._id_counter = 0


def _build_survival_engine():
    obstacles, agents = create_map_by_name('default')
    comms = CommunicationNetwork(
        topology='neighbors',
        max_distance=500,
        rate_limit_per_second=None
    )
    mode = SurvivalMode(time_limit=None)
    mode.initialize(agents)
    return GameEngine(mode, comms, agents, obstacles)


def test_deterministic_ticks_with_seed():
    _reset_entity_counters()
    random.seed(123)
    engine_a = _build_survival_engine()
    for _ in range(3):
        engine_a.update(1, force=True)
    state_a = engine_a.get_state()

    _reset_entity_counters()
    random.seed(123)
    engine_b = _build_survival_engine()
    for _ in range(3):
        engine_b.update(1, force=True)
    state_b = engine_b.get_state()

    assert state_a == state_b


def test_projectile_hits_obstacle_with_tunneling_check():
    _reset_entity_counters()
    obstacle = Obstacle(100, 100, 20, 20, destructible=True, hp=10)
    mode = SurvivalMode(time_limit=None)
    mode.initialize([])
    engine = GameEngine(mode, CommunicationNetwork(), [], [obstacle])
    engine_obstacle = engine.obstacles[0]

    start = Vector2D(50, 110)
    projectile = Projectile(start, Vector2D(1, 0), damage=100, owner_id='tester', team_id=TEAM_1_ID)
    engine.projectiles.append(projectile)

    engine.step(dt=0.5, force=True)

    assert engine_obstacle.destroyed is True
    assert not any(p.active for p in engine.projectiles)


def test_projectile_hits_agent_and_applies_damage():
    _reset_entity_counters()
    agent = Agent(Vector2D(200, 200), TEAM_2_ID, AGENT_ROLES['ASSAULT'])
    mode = SurvivalMode(time_limit=None)
    mode.initialize([agent])
    engine = GameEngine(mode, CommunicationNetwork(), [agent], [])
    engine.ai_controllers = {}

    dt = 0.1
    travel = PROJECTILE_SPEED * dt
    projectile = Projectile(
        Vector2D(agent.position.x - travel, agent.position.y),
        Vector2D(1, 0),
        damage=agent.hp + 10,
        owner_id='tester',
        team_id=TEAM_1_ID
    )
    engine.projectiles.append(projectile)

    engine.step(dt=dt, force=True)

    assert agent.alive is False
    assert agent.hp == 0
    assert not any(p.active for p in engine.projectiles)


def test_respawn_koth_restores_agent():
    _reset_entity_counters()
    obstacles, agents = create_map_by_name('default')
    zone_center = get_koth_zone_center()
    mode = KOTHMode(zone_center, respawn_cooldown=0.05)
    engine = GameEngine(mode, CommunicationNetwork(), agents, obstacles)

    agent = agents[0]
    agent.alive = False
    agent.hp = 0
    engine._handle_agent_death(agent)

    assert agent.respawn_timer is not None
    engine._update_respawn_timers(0.1)

    assert agent.alive is True
    assert agent.respawn_timer is None
    assert agent.hp == agent.max_hp
    assert agent.ammo == agent.max_ammo
    assert agent.is_reloading is False
    assert all(
        not circle_rectangle_collision(agent.position, agent.radius, obs.rect)
        for obs in engine.obstacles
        if not obs.destroyed
    )


def test_respawn_ctf_restores_agent():
    _reset_entity_counters()
    obstacles, agents = create_map_by_name('default')
    team1_base, team2_base = get_team_bases()
    mode = CTFMode(team1_base, team2_base, respawn_cooldown=0.05)
    engine = GameEngine(mode, CommunicationNetwork(), agents, obstacles)

    agent = agents[0]
    agent.alive = False
    agent.hp = 0
    engine._handle_agent_death(agent)

    assert agent.respawn_timer is not None
    engine._update_respawn_timers(0.1)

    assert agent.alive is True
    assert agent.respawn_timer is None
    assert agent.hp == agent.max_hp
    assert agent.ammo == agent.max_ammo
    assert agent.is_reloading is False
    assert all(
        not circle_rectangle_collision(agent.position, agent.radius, obs.rect)
        for obs in engine.obstacles
        if not obs.destroyed
    )


def test_survival_elimination_sets_winner():
    _reset_entity_counters()
    obstacles, agents = create_map_by_name('default')
    mode = SurvivalMode(time_limit=None)
    mode.initialize(agents)
    engine = GameEngine(mode, CommunicationNetwork(), agents, obstacles)

    for agent in agents:
        if agent.team_id == TEAM_2_ID:
            agent.alive = False
            agent.hp = 0

    engine.update(1, force=True)

    assert engine.game_mode.game_over is True
    assert engine.game_mode.winner == TEAM_1_ID
    assert engine.game_mode.resolution == 'elimination'
    assert engine.game_mode.resolution_detail == 'team_2_eliminated'


def test_survival_time_limit_tie():
    _reset_entity_counters()
    obstacles, agents = create_map_by_name('default')
    mode = SurvivalMode(time_limit=0.01)
    mode.initialize(agents)
    engine = GameEngine(mode, CommunicationNetwork(), agents, obstacles)

    engine.update(num_steps=1, dt=0.1, force=True)

    assert engine.game_mode.game_over is True
    assert engine.game_mode.winner is None
    assert engine.game_mode.resolution == 'time_limit'
    assert engine.game_mode.resolution_detail == 'damage_tie'


def test_ctf_capture_triggers_round_reset():
    _reset_entity_counters()
    team1_base, team2_base = get_team_bases()
    agent1 = Agent(Vector2D(team1_base.x, team1_base.y), TEAM_1_ID, AGENT_ROLES['LEADER'])
    agent2 = Agent(Vector2D(team2_base.x, team2_base.y), TEAM_2_ID, AGENT_ROLES['ASSAULT'])
    mode = CTFMode(team1_base, team2_base, respawn_cooldown=0.05)
    engine = GameEngine(mode, CommunicationNetwork(), [agent1, agent2], [])
    engine.ai_controllers = {}

    enemy_flag = engine.game_mode.flags[TEAM_2_ID]
    own_flag = engine.game_mode.flags[TEAM_1_ID]
    enemy_flag.pick_up(agent1)
    own_flag.return_home()
    agent1.position = Vector2D(team1_base.x, team1_base.y)

    engine.step(dt=DELTA_TIME, force=True)

    assert engine.game_mode.captures[TEAM_1_ID] == 1
    assert engine.game_mode.round_reset_requested is False
    assert engine.projectiles == []


def test_agent_clamped_to_bounds():
    _reset_entity_counters()
    agent = Agent(Vector2D(MAP_WIDTH - 1, MAP_HEIGHT - 1), TEAM_1_ID, AGENT_ROLES['ASSAULT'])
    agent.velocity = Vector2D(5000, 5000)
    agent.update(1.0)

    assert agent.position.x <= MAP_WIDTH - agent.radius
    assert agent.position.y <= MAP_HEIGHT - agent.radius
    assert agent.position.x >= agent.radius
    assert agent.position.y >= agent.radius


def test_agent_pushed_out_of_obstacle():
    _reset_entity_counters()
    obstacle = Obstacle(100, 100, 60, 60, destructible=False)
    agent = Agent(Vector2D(120, 120), TEAM_1_ID, AGENT_ROLES['ASSAULT'])
    controller = AIController(agent)
    agent.target_position = Vector2D(agent.position.x, agent.position.y)

    for _ in range(3):
        controller._move_with_separation([agent], [obstacle], dt=0.1)

    assert not circle_rectangle_collision(agent.position, agent.radius, obstacle.rect)
