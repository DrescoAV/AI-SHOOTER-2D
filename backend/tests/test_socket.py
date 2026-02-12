def _find_event(received, name):
    return [event for event in received if event.get('name') == name]


def test_socket_connect_reports_uninitialized(socket_client):
    received = socket_client.get_received()
    state_events = _find_event(received, 'state')

    assert state_events
    payload = state_events[-1]['args'][0]
    assert payload['success'] is False
    assert payload['error'] == 'Game not initialized'


def test_socket_control_action_step_returns_state(socket_client):
    socket_client.get_received()
    socket_client.emit('control_action', {'action': 'step', 'payload': {'steps': 2}})
    received = socket_client.get_received()
    responses = _find_event(received, 'control_response')

    assert responses
    payload = responses[-1]['args'][0]
    assert payload['success'] is True
    assert payload['action'] == 'step'
    assert payload['state']['tick'] == 2


def test_socket_request_state_returns_state(socket_client):
    socket_client.get_received()
    socket_client.emit('control_action', {'action': 'step', 'payload': {'steps': 1}})
    socket_client.get_received()

    socket_client.emit('request_state')
    received = socket_client.get_received()
    state_events = _find_event(received, 'state')

    assert state_events
    payload = state_events[-1]['args'][0]
    assert payload['success'] is True
    assert 'state' in payload


def test_socket_unknown_action_reports_error(socket_client):
    socket_client.get_received()
    socket_client.emit('control_action', {'action': 'unknown_action'})
    received = socket_client.get_received()
    responses = _find_event(received, 'control_response')

    assert responses
    payload = responses[-1]['args'][0]
    assert payload['success'] is False
    assert payload['error'] == 'Unknown action'
