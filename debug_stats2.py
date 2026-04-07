import re, struct, sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

for fname in ['0007.wrpl', '0001.wrpl']:
    with open(f'dist/replays/TEST/{fname}', 'rb') as f:
        data = f.read()
    m = re.search(b'timePlayed', data)
    if not m:
        continue
    print(f'\n=== {fname} timePlayed @ {m.start():#08x} ===')

    # name table 구축
    name_table_start = m.start()
    strings = {}
    idx = 0
    pos = name_table_start
    while pos < name_table_start + 12000:
        nul = data.find(b'\x00', pos, name_table_start + 12000)
        if nul == -1:
            break
        s = data[pos:nul]
        try:
            decoded = s.decode('utf-8')
        except:
            decoded = None
        strings[idx] = decoded if decoded is not None else repr(bytes(s[:30]))
        idx += 1
        pos = nul + 1
        if idx > 200:
            break

    print(f'Strings 50-75:')
    for i in range(50, 76):
        print(f'  [{i}] {strings.get(i)}')

    # userId 패턴 탐색
    print('\nuserId records:')
    for m2 in re.finditer(b'\x15\x00\x00\x01.\x00\x00\x80', data):
        pos2 = m2.start()
        str_idx = data[pos2 + 4]
        uid = strings.get(str_idx, f'str[{str_idx}]')
        # 주변 30 레코드 파싱
        rec = {}
        p = pos2 + 8
        for _ in range(40):
            if p + 8 > len(data): break
            ni = struct.unpack_from('<I', data, p)[0] & 0xFFFFFF
            tp = data[p + 3]
            val = struct.unpack_from('<I', data, p + 4)[0]
            rec[ni] = (tp, val)
            p += 8
            if data[p:p+4] == b'\x15\x00\x00\x01':
                break
        name_val = rec.get(3, (None, None))[1]
        clan_val = rec.get(4, (None, None))[1]
        kills = rec.get(5, (None, 0))[1]
        gkills = rec.get(6, (None, 0))[1]
        hkills = rec.get(7, (None, 0))[1]
        deaths = rec.get(14, (None, 0))[1]
        score  = rec.get(17, (None, 0))[1]
        team   = rec.get(35, (None, 0))[1]
        assists = rec.get(13, (None, 0))[1]
        name_str = strings.get(name_val, f'str[{name_val}]') if name_val is not None else None
        clan_str = strings.get(clan_val, f'str[{clan_val}]') if clan_val is not None else None
        print(f'  {pos2:#08x} uid={uid} team={team} kills={kills}/{gkills}/{hkills} deaths={deaths} assists={assists} score={score}')
        print(f'             name_idx={name_val}->[{name_str}]  clan_idx={clan_val}->[{clan_str}]')
