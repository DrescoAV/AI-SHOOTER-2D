from analytics.stats import GameAnalytics


def _agent(agent_id, team_id, role, hp, alive, shots_fired, distance_traveled, damage_dealt, damage_taken):
    return {
        'id': agent_id,
        'team_id': team_id,
        'role': role,
        'hp': hp,
        'alive': alive,
        'shots_fired': shots_fired,
        'distance_traveled': distance_traveled,
        'damage_dealt': damage_dealt,
        'damage_taken': damage_taken
    }


def test_generate_report_basic_fields():
    agent1 = _agent('agent_1_0', 1, 'leader', 80, True, 5, 12.5, 20, 5)
    agent2 = _agent('agent_2_0', 2, 'assault', 0, False, 3, 7.0, 0, 20)

    state_history = [
        {
            'tick': 0,
            'game_time': 0.0,
            'agents': [agent1, agent2],
            'game_mode': {'mode': 'survival', 'winner': None}
        },
        {
            'tick': 10,
            'game_time': 10.0,
            'agents': [agent1, agent2],
            'game_mode': {'mode': 'survival', 'winner': 1}
        }
    ]

    events = [
        {
            'type': 'agent_hit',
            'timestamp': 5.0,
            'data': {'attacker_id': 'agent_1_0', 'victim_id': 'agent_2_0', 'damage': 20}
        },
        {
            'type': 'agent_killed',
            'timestamp': 6.0,
            'data': {'killer_id': 'agent_1_0', 'victim_id': 'agent_2_0'}
        }
    ]

    analytics = GameAnalytics(state_history, events)
    report = analytics.generate_comprehensive_report()

    assert report['game_mode'] == 'survival'
    assert report['total_ticks'] == 10
    assert report['total_time'] == 10.0
    assert report['winner'] == 1
    assert len(report['agent_stats']) == 2

    agent1_stats = next(stat for stat in report['agent_stats'] if stat['agent_id'] == 'agent_1_0')
    agent2_stats = next(stat for stat in report['agent_stats'] if stat['agent_id'] == 'agent_2_0')

    assert agent1_stats['dps'] == 2.0
    assert agent1_stats['kda']['kills'] == 1
    assert agent2_stats['dtps'] == 2.0

    team_summary = report['team_summary']
    assert team_summary['team1']['avg_hp_remaining'] == 80.0
    assert team_summary['team2']['avg_hp_remaining'] == 0.0
    assert team_summary['team2']['avg_survival_time'] == 6.0


def test_report_returns_error_without_data():
    analytics = GameAnalytics([], [])
    report = analytics.generate_comprehensive_report()

    assert report['error'] == 'No data available'
