import struct, sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

name_table_start = data.index(b'timePlayed\x00')

# name table parsing
strings = []
pos = name_table_start
while pos - name_table_start < 3500:
    nxt = data.find(b'\x00', pos)
    if nxt == -1: break
    raw = data[pos:nxt]
    strings.append((pos - name_table_start, raw))
    pos = nxt + 1

def get_str(idx):
    if idx < len(strings):
        return strings[idx][1].decode('utf-8', errors='replace')
    return 'str' + str(idx)

# find userId records
uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))
print('Found', len(uid_positions)-1, 'userId records')
print('name_table_start=0x%x' % name_table_start)

def read_record(pos):
    ni = struct.unpack_from('<I', data, pos)[0] & 0x00FFFFFF
    tp = data[pos + 3]
    val = struct.unpack_from('<I', data, pos + 4)[0]
    return ni, tp, val

def str_at_offset(byte_offset):
    p = name_table_start + byte_offset
    if p < 0 or p >= len(data): return b'', ''
    nul = data.find(b'\x00', p, p + 200)
    raw = data[p:nul] if nul != -1 else b''
    return raw, raw.decode('utf-8', errors='replace')

def clean_utf8(raw):
    for i in range(len(raw)):
        chunk = raw[i:]
        try:
            s = chunk.decode('utf-8')
            if s and s[0] >= ' ': return s
        except: pass
    return raw.decode('utf-8', errors='replace')

players = []
for idx in range(len(uid_positions) - 1):
    block_start = uid_positions[idx][0]
    block_end   = uid_positions[idx + 1][0]
    uid_str_idx = uid_positions[idx][1]
    uid_val     = get_str(uid_str_idx)
    fields = {}
    for rp in range(block_start, min(block_end, block_start + 256), 8):
        if rp + 8 > len(data): break
        ni, tp, val = read_record(rp)
        if ni not in fields:
            fields[ni] = (tp, val)
    p = {'uid': uid_val, 'fields': fields, 'block_start': block_start}
    for ni_code, key in [(5,'kills'),(14,'deaths'),(17,'score'),(13,'assists'),(0x23,'team')]:
        p[key] = fields.get(ni_code, (0, 0))[1]
    for ni_code, key in [(3,'name_val'),(4,'clan_val')]:
        if ni_code in fields:
            tp_v, val = fields[ni_code]
            p[key] = val if tp_v == 0x01 else None
        else:
            p[key] = None
    players.append(p)

print('\n=== Player blocks ===')
for p in players:
    uid = p['uid']
    team = p.get('team', 0)
    kills = p.get('kills', 0)
    deaths = p.get('deaths', 0)
    score = p.get('score', 0)
    nv = p.get('name_val')
    cv = p.get('clan_val')
    print('UID=%-15s  team=%d  kills=%d  deaths=%d  score=%d' % (uid, team, kills, deaths, score))
    
    if isinstance(nv, int):
        raw467, s467 = str_at_offset(467 + nv)
        clean_name = clean_utf8(raw467) if raw467 else ''
        print('  name_val=%d  base=467 -> offset=%d  "%s"' % (nv, 467+nv, clean_name))
    
    if isinstance(cv, int):
        for base in [467, 480, 490, 498, 502]:
            rawc, sc = str_at_offset(base + cv)
            cc = clean_utf8(rawc) if rawc else ''
            print('  clan_val=%d  base=%d -> offset=%d  "%s"' % (cv, base, base+cv, cc))
    print()

name_vals = [p.get('name_val') for p in players if isinstance(p.get('name_val'), int)]
print('name_vals:', name_vals)
print('diffs:    ', [name_vals[i+1]-name_vals[i] for i in range(len(name_vals)-1)])

print('\n=== strings [50..73] ===')
for i in range(50, 74):
    if i < len(strings):
        bo, raw = strings[i]
        disp = raw.decode('utf-8', errors='replace')[:40]
        print('  [%3d] byte_off=%5d  len=%3d  %r' % (i, bo, len(raw), disp))

with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

name_table_start = data.index(b'timePlayed\x00')
print(f'Name table start: {name_table_start:#010x}')

# ─── 1. name table 전체 문자열 목록 + byte_offset ─────────────────────────────
strings = []      # (byte_offset, string_bytes)
pos = name_table_start
while True:
    nxt = data.find(b'\x00', pos)
    if nxt == -1 or nxt - name_table_start > 3000:
        break
    s = data[pos:nxt]
    byte_offset = pos - name_table_start
    try:
        disp = s.decode('utf-8', errors='replace')[:40]
    except:
        disp = repr(s[:20])
    strings.append((byte_offset, s, disp))
    pos = nxt + 1
    if pos - name_table_start > 3000:
        break

print(f'\n=== name table strings ({len(strings)} total) ===')
for i, (bo, raw, disp) in enumerate(strings[:90]):
    marker = '  <<<CTEXT' if any(c >= 0x80 for c in raw[:5]) else ''
    print(f'  [{i:3d}] byte_off={bo:5d}  {disp!r}{marker}')

# ─── 2. binary records 분석: ni=3(name)와 ni=4(clanTag) 레코드 찾기 ──────────
# binary records start: find first userId record with 0x80 flag
# pattern: 15 00 00 01 XX 00 00 80
import re
uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
uid_matches = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
print(f'\n=== userId binary records ({len(uid_matches)}) ===')

field_names = [s[2] for s in strings]  # index → display string

def read_record_at(pos):
    ni = struct.unpack_from('<I', data, pos)[0] & 0x00FFFFFF
    tp = data[pos + 3]
    val = struct.unpack_from('<I', data, pos + 4)[0]
    return ni, tp, val

def find_string_at_byte_offset(byte_offset_from_nt_start):
    p = name_table_start + byte_offset_from_nt_start
    if p < 0 or p >= len(data):
        return None, None
    nul = data.find(b'\x00', p, p + 200)
    if nul == -1:
        return None, None
    raw = data[p:nul]
    try:
        return raw, raw.decode('utf-8', errors='replace')
    except:
        return raw, repr(raw)

def strip_garbage_prefix(raw):
    """UTF-8 유효한 시작 위치 찾기"""
    for i in range(len(raw)):
        chunk = raw[i:]
        try:
            chunk.decode('utf-8')
            if chunk and chunk[0] >= 0x20:
                return chunk.decode('utf-8', errors='replace')
        except:
            pass
    return raw.decode('utf-8', errors='replace')

# 각 userId 레코드 주변을 스캔해서 name/clanTag 레코드 찾기
print('\n=== Per-player name/clanTag analysis ===')
for uid_pos, uid_str_idx in uid_matches:
    uid_str = strings[uid_str_idx][2] if uid_str_idx < len(strings) else f'idx{uid_str_idx}'
    
    # 이 userId 레코드 주변 ±80 bytes 안에서 name/clanTag 레코드 찾기
    name_val = None
    clan_val = None
    team_val = None
    
    for off in range(-8*5, 8*30, 8):
        rp = uid_pos + off
        if rp < 0 or rp + 8 > len(data):
            continue
        ni, tp, val = read_record_at(rp)
        if ni == 3 and tp == 0x01:
            name_val = val
        elif ni == 4 and tp == 0x01:
            clan_val = val
        elif ni == 0x23 and tp == 0x02:  # team=0x23=35
            team_val = val
    
    # name_val 해석: base=467
    if name_val is not None:
        raw467, s467 = find_string_at_byte_offset(467 + name_val)
        clean467 = strip_garbage_prefix(raw467) if raw467 else ''
    else:
        clean467 = None
    
    if clan_val is not None:
        raw_clan, s_clan = find_string_at_byte_offset(467 + clan_val)
        clean_clan = strip_garbage_prefix(raw_clan) if raw_clan else ''
    else:
        clean_clan = ''
    
    print(f'  uid={uid_str:12s}  team={team_val}  name_val={name_val}  clan_val={clan_val}')
    print(f'    -> name@467+{name_val}={467+(name_val or 0):5d}: {clean467!r}')
    print(f'    -> clan@467+{clan_val}={467+(clan_val or 0):5d}: {clean_clan!r}')

# ─── 3. 플레이어 이름으로 보이는 문자열의 byte_offset 목록 ──────────────────
print('\n=== Probable player name strings (byte_offset, str) ===')
# 알려진 플레이어 이름들 검색
known_names = ['Betrayer Kharn', 'Ilya2913', '杜野', 'Custodian Guard', 'Pzgr_TS', 
               'Solo Wing Pixy', 'Elite_Guard', 'OTO']
for name in known_names:
    try:
        nb = name.encode('utf-8')
        idx = data.find(nb)
        if idx != -1:
            offset_from_nt = idx - name_table_start
            print(f'  "{name}" at file {idx:#010x}, offset_from_nt={offset_from_nt}')
    except:
        pass
