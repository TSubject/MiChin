import re, struct, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# 0001.wrpl: BLK stats 블록이 있는 파일
with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

name_table_start = data.index(b'timePlayed\x00')

# name table 파싱
strings = []
pos = name_table_start
while pos - name_table_start < 4000:
    nxt = data.find(b'\x00', pos)
    if nxt == -1: break
    strings.append((pos - name_table_start, data[pos:nxt]))
    pos = nxt + 1

def get_str(idx):
    return strings[idx][1].decode('utf-8', errors='replace') if idx < len(strings) else ''

# userId 레코드 위치 목록 (pattern: 15 00 00 01 XX 00 00 80)
uid_pat = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pat.finditer(data)]
uid_positions.sort()

print(f'userId records: {len(uid_positions)}')
print(f'name_table_start: {name_table_start:#x}')

# 각 userId 레코드 주변 256바이트 안에서 ni=0x1a (crafts_info=26) 레코드 찾기
# crafts_info 서브블록 안에 슬롯관련 정보가 있을 가능성
print('\n=== crafts_info (ni=26=0x1a) search per player block ===')
uid_positions_sentinel = uid_positions + [(len(data), 0)]

for idx in range(len(uid_positions)):
    block_start = uid_positions[idx][0]
    block_end   = uid_positions_sentinel[idx+1][0]
    uid_str_idx = uid_positions[idx][1]
    uid_val     = get_str(uid_str_idx)
    
    found_fields = {}
    for rp in range(block_start, min(block_end, block_start + 256), 8):
        if rp + 8 > len(data): break
        ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
        tp  = data[rp + 3]
        val = struct.unpack_from('<I', data, rp + 4)[0]
        found_fields[ni] = (tp, val, rp)
    
    # ni=16 (squadId), ni=23 (autoSquad), ni=22 (squadId:0x16=22)
    # ni=0x1a (26=crafts_info) 찾기
    squad_id = found_fields.get(22, (0,0,0))[1]  # ni=22=squadId
    auto_sq  = found_fields.get(23, (0,0,0))[1]  # ni=23=autoSquad
    team     = found_fields.get(0x23, (0,0,0))[1] # ni=35=team
    
    # ni=26 (crafts_info) 이 있으면 그 이후 레코드들 살펴보기
    ci = found_fields.get(26)
    
    print('uid=%-15s team=%d squadId=%d auto=%d ci=%s' % (uid_val, team, squad_id, auto_sq, ci))

# =============================================================================
# 접근 2: 각 wrpl 파일에서 t1_playerNN 패턴 주변에 userId 문자열이 있는지 확인
# =============================================================================
print('\n=== Searching slot patterns near userId strings in ALL wrpl files ===')

import os, glob
wrpl_files = sorted(glob.glob('dist/replays/TEST/*.wrpl'))

slot_pat = re.compile(b'\x0dt([12])_player(\\d{2})_0')

# known userId strings
uid_strings = [get_str(uid_positions[i][1]) for i in range(len(uid_positions))]
print('Known userIds:', uid_strings[:5], '...')

# 모든 wrpl에서 슬롯 패턴 검색 후 주변 ±500 bytes에서 userId 검색
slot_uid_map = {}  # slot -> uid

for fpath in wrpl_files:
    with open(fpath, 'rb') as f:
        d = f.read()
    
    for m in slot_pat.finditer(d):
        team_b = m.group(1)
        slot_b = m.group(2)
        slot_key = 't%s_player%s' % (team_b.decode(), slot_b.decode())
        
        if slot_key in slot_uid_map:
            continue
        
        sp = m.start()
        region = d[max(0, sp-500):sp+100]
        
        for uid in uid_strings:
            if uid and uid.encode('ascii', errors='ignore') and uid.isdigit():
                ub = uid.encode('ascii')
                if ub in region:
                    rpos = region.find(ub)
                    dist = rpos - 500  # relative to slot
                    if slot_key not in slot_uid_map:
                        slot_uid_map[slot_key] = []
                    slot_uid_map[slot_key].append((uid, dist))

print('\nSlot -> userId mappings found:')
for slot, vals in sorted(slot_uid_map.items()):
    print(' ', slot, '->', vals)
