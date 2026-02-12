import copy
import os
import sys

import pytest

TEST_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if TEST_ROOT not in sys.path:
    sys.path.insert(0, TEST_ROOT)

import app as app_module

DEFAULT_CONFIG = {
    'mode': 'survival',
    'communication_topology': 'neighbors',
    'map': 'default',
    'max_distance': 500,
    'rate_limit_per_second': None,
    'survival_time_limit': None,
    'koth_respawn_cooldown': app_module.KOTH_RESPAWN_COOLDOWN_DEFAULT,
    'ctf_respawn_cooldown': app_module.CTF_RESPAWN_COOLDOWN_DEFAULT
}


@pytest.fixture(autouse=True)
def reset_app_state(monkeypatch):
    app_module.game_engine = None
    app_module.last_update_time = None
    app_module.state_broadcast_thread = None
    app_module.replay_archive = []
    app_module.replay_id_seq = 0
    app_module.current_config = copy.deepcopy(DEFAULT_CONFIG)
    monkeypatch.setattr(app_module, 'ensure_state_broadcaster', lambda: None)
    yield


@pytest.fixture
def client():
    app_module.app.testing = True
    return app_module.app.test_client()


@pytest.fixture
def socket_client():
    client = app_module.socketio.test_client(app_module.app)
    try:
        yield client
    finally:
        client.disconnect()
