"""
Flask API for the 2D shooter.
Endpoints: start, stop, step, state, stats, logs, configure.
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import os
import sys
import time
import copy
from threading import Lock

sys.path.insert(0, os.path.dirname(__file__))

from engine.game_engine import GameEngine
from engine.game_modes import SurvivalMode, KOTHMode, CTFMode
from engine.communication import CommunicationNetwork
from engine.physics import Vector2D
from engine.constants import *
from maps.default_map import create_custom_map, create_map_by_name, get_team_bases, get_koth_zone_center
from analytics.stats import GameAnalytics

def parse_cors_origins(raw_value: str):
    """Parse comma-separated origins from env var into a SocketIO/CORS-friendly value."""
    if not raw_value or raw_value.strip() == '*':
        return '*'

    origins = [origin.strip() for origin in raw_value.split(',') if origin.strip()]
    return origins if origins else '*'

def parse_env_flag(value: str, default: bool = False) -> bool:
    """Parse booleans from environment variables in a predictable way."""
    if value is None:
        return default

    normalized = str(value).strip().lower()
    if normalized in {'1', 'true', 'yes', 'on'}:
        return True
    if normalized in {'0', 'false', 'no', 'off'}:
        return False
    return default

def parse_env_port(value: str, default: int = 8000) -> int:
    """Return a valid TCP port from env var input, or fallback."""
    try:
        parsed = int(value)
        if 1 <= parsed <= 65535:
            return parsed
    except (TypeError, ValueError):
        pass
    return default

CORS_ALLOWED_ORIGINS = parse_cors_origins(os.getenv('CORS_ALLOWED_ORIGINS', '*'))

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": CORS_ALLOWED_ORIGINS}})
socketio = SocketIO(app, cors_allowed_origins=CORS_ALLOWED_ORIGINS, async_mode="threading")

game_engine = None
current_config = {
    'mode': 'survival',
    'communication_topology': 'neighbors',
    'map': 'default',
    'max_distance': 500,
    'rate_limit_per_second': None,
    'survival_time_limit': None,
    'koth_respawn_cooldown': KOTH_RESPAWN_COOLDOWN_DEFAULT,
    'ctf_respawn_cooldown': CTF_RESPAWN_COOLDOWN_DEFAULT
}
last_update_time = None
state_broadcast_thread = None
state_thread_lock = Lock()
STATE_EVENT = 'state'
MAX_REPLAYS = 5
replay_archive = []
replay_id_seq = 0
SPEED_MIN = 0.5
SPEED_MAX = 5.0
speed_multiplier = 1.0

def ensure_state_broadcaster():
    """Start the background task that pushes state deltas over WebSockets."""
    global state_broadcast_thread

    with state_thread_lock:
        if state_broadcast_thread is None:
            state_broadcast_thread = socketio.start_background_task(state_broadcast_loop)

def state_broadcast_loop():
    """Continuously broadcast the game state to all connected clients."""
    global game_engine

    while True:
        socketio.sleep(1.0 / TICK_RATE)

        if not game_engine:
            continue

        advance_game_tick()
        socketio.emit(STATE_EVENT, {
            'success': True,
            'state': game_engine.get_state()
        })

def serialize_replay_meta(entry: dict) -> dict:
    """Return replay metadata without the full frame payload."""
    return {
        'id': entry.get('id'),
        'created_at': entry.get('created_at'),
        'mode': entry.get('mode'),
        'map': entry.get('map'),
        'frame_count': entry.get('frame_count'),
        'tick': entry.get('tick'),
        'game_time': entry.get('game_time'),
        'winner': entry.get('winner'),
        'game_over': entry.get('game_over')
    }

def archive_replay() -> bool:
    """Snapshot the latest replay into the rolling archive."""
    global replay_id_seq

    if not game_engine:
        return False

    replay_data = game_engine.get_replay_data()
    if not replay_data:
        return False

    last_state = replay_data[-1] if replay_data else {}
    mode_state = last_state.get('game_mode') or {}
    frame_count = len(replay_data)

    if replay_archive:
        last_entry = replay_archive[-1]
        if (last_entry.get('frame_count') == frame_count
                and last_entry.get('tick') == last_state.get('tick')
                and last_entry.get('game_time') == last_state.get('game_time')):
            return False

    replay_id_seq += 1
    entry = {
        'id': replay_id_seq,
        'created_at': time.time(),
        'mode': current_config.get('mode'),
        'map': current_config.get('map'),
        'frame_count': frame_count,
        'tick': last_state.get('tick'),
        'game_time': last_state.get('game_time'),
        'winner': mode_state.get('winner'),
        'game_over': mode_state.get('game_over'),
        'replay_data': copy.deepcopy(replay_data)
    }

    replay_archive.append(entry)
    if len(replay_archive) > MAX_REPLAYS:
        replay_archive.pop(0)

    return True

def advance_game_tick():
    """Advance simulation ticks based on real elapsed time to match TICK_RATE."""
    global game_engine, last_update_time, speed_multiplier

    if not game_engine:
        return

    now = time.time()
    if last_update_time is None:
        last_update_time = now
        return

    elapsed = now - last_update_time
    scaled_elapsed = max(0.0, elapsed * speed_multiplier)
    game_engine.update(dt=scaled_elapsed)
    last_update_time = now

def set_speed_internal(data: dict):
    """Update the global simulation speed multiplier."""
    global speed_multiplier
    if not data:
        data = {}
    try:
        speed = float(data.get('speed', 1.0))
    except (TypeError, ValueError):
        return {'success': False, 'error': 'Invalid speed value'}
    speed = max(SPEED_MIN, min(SPEED_MAX, speed))
    speed_multiplier = speed
    return {'success': True, 'speed': speed_multiplier}
       
def initialize_game(config: dict):
    """Initialize a new game instance with the given configuration."""
    global game_engine, last_update_time
    

    if config.get('custom_map'):
        obstacles, agents = create_custom_map(config)
    else:
        selected_map = config.get('map') or config.get('map_name') or 'default'
        obstacles, agents = create_map_by_name(selected_map)
    
    communication_network = CommunicationNetwork(
        topology=config.get('communication_topology', 'neighbors'),
        max_distance=config.get('max_distance'),
        rate_limit_per_second=config.get('rate_limit_per_second')
    )
    
    mode_name = config.get('mode', 'survival')
    
    if mode_name == 'survival':
        time_limit = config.get('survival_time_limit')
        try:
            if time_limit is not None:
                time_limit = float(time_limit)
                if time_limit <= 0:
                    time_limit = None
        except (TypeError, ValueError):
            time_limit = None
        game_mode = SurvivalMode(time_limit=time_limit)
        game_mode.initialize(agents)
    elif mode_name == 'koth':
        zone_center = get_koth_zone_center()
        respawn_cooldown = config.get('koth_respawn_cooldown', KOTH_RESPAWN_COOLDOWN_DEFAULT)
        try:
            respawn_cooldown = float(respawn_cooldown)
            if respawn_cooldown < 0:
                respawn_cooldown = 0.0
        except (TypeError, ValueError):
            respawn_cooldown = KOTH_RESPAWN_COOLDOWN_DEFAULT
        game_mode = KOTHMode(zone_center, respawn_cooldown=respawn_cooldown)
    elif mode_name == 'ctf':
        team1_base, team2_base = get_team_bases()
        respawn_cooldown = config.get('ctf_respawn_cooldown', CTF_RESPAWN_COOLDOWN_DEFAULT)
        try:
            respawn_cooldown = float(respawn_cooldown)
            if respawn_cooldown < 0:
                respawn_cooldown = 0.0
        except (TypeError, ValueError):
            respawn_cooldown = CTF_RESPAWN_COOLDOWN_DEFAULT
        game_mode = CTFMode(team1_base, team2_base, respawn_cooldown=respawn_cooldown)
    else:
        game_mode = SurvivalMode()
        game_mode.initialize(agents)
    
    game_engine = GameEngine(game_mode, communication_network, agents, obstacles)
    last_update_time = time.time()
    ensure_state_broadcaster()
    
    return game_engine

def configure_game_internal(data: dict):
    """Update global configuration and restart the engine."""
    global current_config

    if not data:
        data = {}

    current_config.update(data)
    initialize_game(current_config)

    return {
        'success': True,
        'config': current_config
    }

def start_game_internal():
    """Start or resume the running simulation."""
    global game_engine, last_update_time

    if game_engine is None:
        initialize_game(current_config)

    game_engine.start()
    last_update_time = time.time()

    return {
        'success': True,
        'state': game_engine.get_state()
    }

def stop_game_internal():
    """Stop the simulation loop."""
    global game_engine, last_update_time

    if game_engine:
        game_engine.stop()
        archive_replay()
        last_update_time = None
        return {
            'success': True,
            'state': game_engine.get_state()
        }

    return {'success': False, 'error': 'Game not initialized'}

def pause_game_internal():
    """Pause the simulation."""
    global game_engine, last_update_time

    if game_engine:
        game_engine.pause()
        last_update_time = time.time()
        return {
            'success': True,
            'state': game_engine.get_state()
        }

    return {'success': False, 'error': 'Game not initialized'}

def resume_game_internal():
    """Resume a paused simulation."""
    global game_engine, last_update_time

    if game_engine:
        game_engine.resume()
        last_update_time = time.time()
        return {
            'success': True,
            'state': game_engine.get_state()
        }

    return {'success': False, 'error': 'Game not initialized'}

def step_game_internal(steps: int = 1):
    """Advance the simulation by a fixed number of ticks."""
    global game_engine, last_update_time

    if game_engine is None:
        initialize_game(current_config)

    game_engine.update(steps, force=True)
    last_update_time = time.time()

    return {
        'success': True,
        'state': game_engine.get_state()
    }

def reset_game_internal(new_config: dict = None):
    """Reset the game, optionally applying a new configuration."""
    global game_engine, last_update_time, current_config

    archive_replay()

    if new_config:
        current_config.update(new_config)

    initialize_game(current_config)
    last_update_time = time.time()

    return {
        'success': True,
        'state': game_engine.get_state()
    }

def rematch_internal():
    """Reset only the round (rematch) without clearing the wins."""
    global game_engine, last_update_time

    if not game_engine:
        initialize_game(current_config)

    archive_replay()
    game_engine.reset_round_only()
    last_update_time = time.time()

    return {
        'success': True,
        'state': game_engine.get_state()
    }


@socketio.on('connect')
def handle_socket_connect():
    """Emit the current state when a client connects."""
    if game_engine:
        emit(STATE_EVENT, {
            'success': True,
            'state': game_engine.get_state()
        }, to=request.sid)
    else:
        emit(STATE_EVENT, {'success': False, 'error': 'Game not initialized'}, to=request.sid)


@socketio.on('request_state')
def handle_state_request():
    """Allow clients to request a one-off snapshot."""
    if game_engine:
        emit(STATE_EVENT, {
            'success': True,
            'state': game_engine.get_state()
        }, to=request.sid)
    else:
        emit(STATE_EVENT, {'success': False, 'error': 'Game not initialized'}, to=request.sid)


@socketio.on('control_action')
def handle_control_action(data):
    """Execute control commands (start/stop/step/reset) over WebSocket."""
    action = (data or {}).get('action')
    payload = (data or {}).get('payload') or {}

    handlers = {
        'start': start_game_internal,
        'stop': stop_game_internal,
        'pause': pause_game_internal,
        'resume': resume_game_internal
    }

    result = {'success': False, 'error': 'Unknown action'}

    try:
        if action == 'step':
            steps = int(payload.get('steps', 1))
            result = step_game_internal(steps)
        elif action == 'reset':
            result = reset_game_internal(payload.get('config'))
        elif action == 'configure':
            result = configure_game_internal(payload.get('config') or {})
        elif action == 'set_speed':
            result = set_speed_internal(payload)
        elif action == 'rematch':
            result = rematch_internal()
        elif action in handlers:
            result = handlers[action]()
    except Exception as exc:
        result = {'success': False, 'error': str(exc)}

    emit('control_response', {
        'action': action,
        **result
    }, to=request.sid)


@socketio.on('player_input')
def handle_player_input(data):
    """Record arbitrary player inputs for debugging or interactive control."""
    payload = data or {}

    if game_engine and getattr(game_engine, 'logger', None):
        game_engine.logger.log_event('player_input', {
            'payload': payload,
            'tick': game_engine.tick,
            'game_time': game_engine.game_time
        })

    emit('player_input_ack', {'success': True}, to=request.sid)


@app.route('/api/config', methods=['POST'])
def configure_game():
    """Configure global game parameters."""
    data = request.json or {}
    return jsonify(configure_game_internal(data))


@app.route('/api/start', methods=['POST'])
def start_game():
    """Start the game loop."""
    return jsonify(start_game_internal())


@app.route('/api/stop', methods=['POST'])
def stop_game():
    """Stop the game loop."""
    return jsonify(stop_game_internal())


@app.route('/api/pause', methods=['POST'])
def pause_game():
    """Pause the game loop."""
    return jsonify(pause_game_internal())


@app.route('/api/resume', methods=['POST'])
def resume_game():
    """Resume the game after a pause."""
    return jsonify(resume_game_internal())


@app.route('/api/step', methods=['POST'])
def step_game():
    """Run a single tick (or multiple) for debugging."""
    data = request.json or {}
    steps = data.get('steps', 1)
    return jsonify(step_game_internal(steps))


@app.route('/api/reset', methods=['POST'])
def reset_game():
    """Reset the game to its initial state."""
    data = request.json or {}
    config_override = data.get('config')
    return jsonify(reset_game_internal(config_override))

@app.route('/api/rematch', methods=['POST'])
def rematch():
    """Reset only the round (rematch) without clearing the wins."""
    return jsonify(rematch_internal())


@app.route('/api/state', methods=['GET'])
def get_state():
    """Return the current game state."""
    global game_engine, state_broadcast_thread
    
    if game_engine:
        if state_broadcast_thread is None:
            advance_game_tick()
        return jsonify({
            'success': True,
            'state': game_engine.get_state()
        })
    
    return jsonify({'success': False, 'error': 'Game not initialized'})


        
@app.route('/api/logs', methods=['GET'])
def get_logs():
    """Return all game logs."""
    global game_engine
    
    if game_engine:
        return jsonify({
            'success': True,
            'logs': game_engine.get_logs()
        })
    
    return jsonify({'success': False, 'error': 'Game not initialized'})


@app.route('/api/messages', methods=['GET'])
def get_messages():
    """Return the message log, optionally filtered by team."""
    global game_engine

    if not game_engine:
        return jsonify({'success': False, 'error': 'Game not initialized'})

    team_param = request.args.get('team')
    team_id = None
    if team_param is not None:
        try:
            team_id = int(team_param)
        except (ValueError, TypeError):
            team_id = None

    data = game_engine.get_message_log(team_id)
    return jsonify({
        'success': True,
        'messages': data.get('messages', []),
        'team_counts': data.get('team_counts', {})
    })


@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    """Return aggregated game analytics."""
    global game_engine
    
    if game_engine:
        analytics = GameAnalytics(
            game_engine.get_replay_data(),
            game_engine.get_logs()
        )
        
        report = analytics.generate_comprehensive_report()
        
        return jsonify({
            'success': True,
            'analytics': report
        })
    
    return jsonify({'success': False, 'error': 'Game not initialized'})


@app.route('/api/replay', methods=['GET'])
def get_replay():
    """Return recorded replay data."""
    global game_engine

    replay_id_param = request.args.get('id')
    selected_entry = None

    if replay_id_param is not None:
        try:
            replay_id = int(replay_id_param)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': 'Invalid replay id'})

        selected_entry = next((entry for entry in replay_archive if entry.get('id') == replay_id), None)
        if not selected_entry:
            return jsonify({'success': False, 'error': 'Replay not found'})
    elif replay_archive:
        selected_entry = replay_archive[-1]

    if selected_entry:
        return jsonify({
            'success': True,
            'replay_data': selected_entry.get('replay_data', []),
            'replay_meta': serialize_replay_meta(selected_entry)
        })

    if game_engine:
        return jsonify({
            'success': True,
            'replay_data': game_engine.get_replay_data()
        })

    return jsonify({'success': False, 'error': 'Game not initialized'})


@app.route('/api/replay/history', methods=['GET'])
def get_replay_history():
    """Return metadata for stored replay snapshots."""
    return jsonify({
        'success': True,
        'replays': [serialize_replay_meta(entry) for entry in replay_archive]
    })


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'game_initialized': game_engine is not None,
        'game_running': game_engine.running if game_engine else False
    })


if __name__ == '__main__':
    host = os.getenv('HOST', '0.0.0.0')
    port = parse_env_port(os.getenv('PORT'), default=8000)
    debug = parse_env_flag(os.getenv('FLASK_DEBUG'), default=False)
    socketio.run(app, host=host, port=port, debug=debug)
