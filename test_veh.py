import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
import parse_replay

data = parse_replay.parse_replay('dist/replays/TEST')

for team_key in ('team01', 'team02'):
    players = data.get(team_key, [])
    print()
    print('=== ' + team_key + ' (' + str(len(players)) + 'name) ===')
    for p in players:
        vehs = p.get('vehicles', [])
        parts = []
        for v in vehs:
            parts.append(v['vehicle'] + '(x' + str(v['num_spawns']) + ')')
        veh_str = ', '.join(parts) if parts else '(none)'
        pid = p.get('player_id', '?')
        print('  ' + pid + '  -> ' + veh_str)
