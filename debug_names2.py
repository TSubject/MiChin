"""
BLK 레코드에서 실제 name_val, clan_val 출력 + strings[] 범위 확인
"""
import sys, io, re, struct
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import os

folder = 'dist/replays/TEST'

def get_files(folder):
    dirfiles = [os.path.join(folder, f) for f in os.listdir(folder)]
    files_match = r".*\d\d\d\d.wrpl$"
    return sorted([os.path.abspath(f) for f in dirfiles if re.search(files_match, f)])

files = get_files(folder)

uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
data = None
for path in files:
    with open(path, 'rb') as f:
        d = f.read()
    if b'timePlayed\x00' in d and uid_pattern.search(d):
        data = d
        break

name_table_start = data.index(b'timePlayed\x00')

# name_table strings 빌드
strings = []
pos = name_table_start
while pos - name_table_start < 5000:
    nxt = data.find(b'\x00', pos)
    if nxt == -1:
        break
    strings.append((pos - name_table_start, data[pos:nxt]))
    pos = nxt + 1

def get_global_str(idx):
    if 0 <= idx < len(strings):
        return strings[idx][1].decode('utf-8', errors='replace')
    return f'[idx={idx}?]'

# base 계산 (현재 코드 로직)
bo_53, raw_53 = strings[53]
base_current = bo_53 + 5 if (raw_53 and raw_53[0] == 0x6c) else bo_53
print(f"name_table_start = 0x{name_table_start:x}")
print(f"strings[53] bo={bo_53}, first_byte=0x{raw_53[0]:02x}")
print(f"base_current = {base_current}")
print()

# 전체 이름 풀 (base 위치에서 데이터 출력)
abs_base = name_table_start + base_current
print(f"=== 이름 풀 (base abs=0x{abs_base:x}) ===")
print("처음 200바이트:")
d200 = data[abs_base:abs_base+200]
print("hex:", d200.hex(' '))
print()

# 이름 풀 내 각 null-terminated 문자열 파싱
print("=== 이름 풀 내 문자열 목록 ===")
p = 0
name_pool = []
while p < 300:
    nxt = d200.find(b'\x00', p)
    if nxt == -1 or nxt > 199:
        break
    s = d200[p:nxt]
    try:
        dec = s.decode('utf-8', errors='replace')
    except:
        dec = repr(s)
    name_pool.append((p, dec))
    print(f"  offset={p:3d}: '{dec}'")
    p = nxt + 1

print()
print("=== BLK 레코드에서 name_val/clan_val 추출 ===")

uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))

def string_at_offset(byte_off_from_nt):
    """base + offset 위치에서 문자열 읽기"""
    p = name_table_start + byte_off_from_nt
    if p <= 0 or p >= len(data):
        return f'[OOB:{byte_off_from_nt}]'
    # UTF-8 fix
    while p > name_table_start and 0x80 <= data[p] <= 0xBF:
        p -= 1
    nul = data.find(b'\x00', p, p + 200)
    raw = data[p:nul] if nul != -1 else b''
    return raw.decode('utf-8', errors='replace')

for idx in range(len(uid_positions) - 1):
    block_start = uid_positions[idx][0]
    block_end   = uid_positions[idx + 1][0]
    uid_str_idx = uid_positions[idx][1]
    uid         = get_global_str(uid_str_idx)

    fields = {}
    scan_end = min(block_end, block_start + 256)
    for rp in range(block_start, scan_end, 8):
        if rp + 8 > len(data):
            break
        ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
        tp  = data[rp + 3]
        val = struct.unpack_from('<I', data, rp + 4)[0]
        if ni not in fields:
            fields[ni] = (tp, val)

    # ni=3 (name), ni=4 (clanTag)
    name_tp, name_val = fields.get(3, (0, 0))
    clan_tp, clan_val = fields.get(4, (0, 0))

    name_str = string_at_offset(base_current + name_val) if name_tp == 0x01 and not (name_val & 0x80000000) else f'[global:{name_val}]'
    clan_str = string_at_offset(base_current + clan_val) if clan_tp == 0x01 and not (clan_val & 0x80000000) else f'[global:{clan_val}]'

    print(f"userId={uid:12s}  name_val={name_val:4d}(0x{name_val:03x}) -> '{name_str}'  |  clan_val={clan_val:4d} -> '{clan_str}'")

print()
print("=== 올바른 base 찾기: base = bo_53 + N에서 N을 0..10 스캔 ===")
# base 위치에서 BLK 헤더 5바이트 구조 파악
for n in range(0, 10):
    p = name_table_start + bo_53 + n
    first_byte = data[p]
    # null terminated string 읽기
    nxt = data.find(b'\x00', p, p+50)
    s = data[p:nxt].decode('utf-8', errors='replace') if nxt != -1 else '?'
    print(f"  base=bo_53+{n} -> byte=0x{first_byte:02x}  string='{s[:30]}'")
