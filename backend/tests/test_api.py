import app as app_module


def test_state_uninitialized_returns_error(client):
    response = client.get('/api/state')
    payload = response.get_json()

    assert payload['success'] is False
    assert 'error' in payload


def test_stop_creates_replay_history(client):
    response = client.post('/api/step', json={'steps': 2})
    assert response.status_code == 200

    response = client.post('/api/stop')
    payload = response.get_json()

    assert payload['success'] is True
    assert 'state' in payload

    history_response = client.get('/api/replay/history')
    history_payload = history_response.get_json()

    assert history_payload['success'] is True
    assert len(history_payload['replays']) == 1
    assert history_payload['replays'][0]['frame_count'] == 2

    replay_id = history_payload['replays'][0]['id']
    replay_response = client.get(f'/api/replay?id={replay_id}')
    replay_payload = replay_response.get_json()

    assert replay_payload['success'] is True
    assert replay_payload['replay_meta']['id'] == replay_id
    assert len(replay_payload['replay_data']) == 2


def test_replay_history_rollover(client):
    for step_count in range(1, app_module.MAX_REPLAYS + 2):
        client.post('/api/step', json={'steps': step_count})
        client.post('/api/stop')
        client.post('/api/reset')

    history_response = client.get('/api/replay/history')
    history_payload = history_response.get_json()

    ids = [entry['id'] for entry in history_payload['replays']]

    assert len(ids) == app_module.MAX_REPLAYS
    assert ids == sorted(ids)
    assert ids[0] == 2
    assert ids[-1] == app_module.MAX_REPLAYS + 1
