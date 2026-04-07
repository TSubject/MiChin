import sys, io, re, struct
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open(r'dist\replays\TEST\0001.wrpl','rb') as f:
    data = f.read()

# name table 구축
name_table_start = data.index(b'timePlayed\x00')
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
    strings[idx] = decoded if decoded else repr(bytes(s[:20]))
    idx += 1
    pos = nul + 1
    if idx > 300:
        break

print(f'name table start: {name_table_start:#08x}, total strings: {idx}')
print()

# userId 레코드 패턴: 15 00 00 01 XX 00 00 80
print('=== userId 레코드 (15 00 00 01 XX 00 00 80) ===')
uid_pat = re.compile(b'\x15\x00\x00\x01.\x00\x00\x80')
for m in uid_pat.finditer(data):
    pos = m.start()
    str_idx = data[pos + 4]
    uid = strings.get(str_idx, f'str[{str_idx}]')

    # 전후 최대 30개 레코드 읽기
    rec_data = {}
    p = pos + 8
    for _ in range(30):
        if p + 8 > len(data):
            break
        ni = struct.unpack_from('<I', data, p)[0] & 0xFFFFFF
        tp = data[p + 3]
        val = struct.unpack_from('<I', data, p + 4)[0]
        rec_data[ni] = (tp, val)
        p += 8
        # 다음 userId 레코드 시작이면 중단
        if data[p:p+4] == b'\x15\x00\x00\x01':
            break

    name_val = rec_data.get(3, (None, None))[1]
    clan_val = rec_data.get(4, (None, None))[1]
    kills    = rec_data.get(5, (None, 0))[1]
    deaths   = rec_data.get(14, (None, 0))[1]
    score    = rec_data.get(17, (None, 0))[1]
    team     = rec_data.get(35, (None, 0))[1]
    assists  = rec_data.get(13, (None, 0))[1]

    name_str = strings.get(name_val, f'str[{name_val}]') if name_val is not None else None
    clan_str = strings.get(clan_val, f'str[{clan_val}]') if clan_val is not None else None

    print(f'  {pos:#08x} userId={uid}  team={team}  kills={kills}  deaths={deaths}  assists={assists}  score={score}')
    print(f'           name_idx={name_val} -> [{name_str}]  clan_idx={clan_val} -> [{clan_str}]')
    print()

# 이름-인덱스 주변 추가 확인
print('=== 인덱스 26,46,0x1a 주변 string 목록 ===')
for i in range(20, 60):
    print(f'  [{i}] {strings.get(i, "??")}')
