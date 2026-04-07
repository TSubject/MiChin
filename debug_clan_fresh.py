"""
BLK 클랜 태그 완전 초기 분석
- clanTag 문자열이 name table에서 어디 있는지
- 각 플레이어의 BLK 레코드 raw 출력
"""
import sys, io, re, struct, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

folder = 'dist/replays/TEST'

def get_files(f):
    return sorted([os.path.abspath(os.path.join(f, x))
                   for x in os.listdir(f) if re.search(r'.*\d\d\d\d\.wrpl$', x)])

uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
data = None
for path in get_files(folder):
    with open(path, 'rb') as fh:
        d = fh.read()
    if b'timePlayed\x00' in d and uid_pattern.search(d):
        data = d
        break

nts = data.index(b'timePlayed\x00')
print(f"name_table_start = 0x{nts:x} ({nts})")

# ─── name table 전체 파싱 ───
strings = []
pos = nts
while pos - nts < 6000:
    nxt = data.find(b'\x00', pos)
    if nxt == -1:
        break
    strings.append((pos - nts, data[pos:nxt]))
    pos = nxt + 1

print(f"strings count = {len(strings)}")
print()

# 'clanTag' 문자열 위치
for i, (off, raw) in enumerate(strings):
    dec = raw.decode('utf-8', 'replace')
    if 'clan' in dec.lower() or 'tag' in dec.lower():
        print(f"strings[{i}] off={off}  '{dec}'")
print()

# strings[] 처음 60개 출력
print("=== strings[0..59] ===")
for i, (off, raw) in enumerate(strings[:60]):
    dec = raw.decode('utf-8', 'replace')
    print(f"  [{i:2d}] off={off:5d}  '{dec[:50]}'")
print()

# ─── 각 플레이어 블록 raw 레코드 전체 출력 ───
uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))

def get_global_str(idx):
    return strings[idx][1].decode('utf-8', 'replace') if 0 <= idx < len(strings) else f'[{idx}]'

print("=== 각 플레이어 BLK 레코드 (처음 3명) ===")
for pidx in range(min(3, len(uid_positions)-1)):
    bs = uid_positions[pidx][0]
    be = uid_positions[pidx+1][0]
    uid = get_global_str(uid_positions[pidx][1])
    print(f"\n--- player userId={uid} block @ 0x{bs:x} ---")
    for rp in range(bs, min(be, bs+256), 8):
        if rp + 8 > len(data):
            break
        ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
        tp  = data[rp + 3]
        val = struct.unpack_from('<I', data, rp + 4)[0]
        # ni가 strings 범위 안이면 이름 출력
        ni_name = strings[ni][1].decode('utf-8','replace') if ni < len(strings) else f'ni={ni}'
        # type 0x01 = string ref, 0x02 = int
        if tp == 0x01:
            # 0x80000000 set → global string index
            if val & 0x80000000:
                ref = get_global_str(val & 0x7FFFFFFF)
                print(f"  0x{rp:x}  ni={ni:3d}({ni_name:15s}) tp=01 val=0x{val:08x} [GLOBAL:{val&0x7fffffff}]={ref!r}")
            else:
                # local string at name_table_start + val
                p2 = nts + val
                nxt2 = data.find(b'\x00', p2, p2+100)
                local = (data[p2:nxt2] if nxt2!=-1 else b'').decode('utf-8','replace')
                print(f"  0x{rp:x}  ni={ni:3d}({ni_name:15s}) tp=01 val={val:5d}(0x{val:04x}) LOCAL={local!r}")
        elif tp == 0x02:
            print(f"  0x{rp:x}  ni={ni:3d}({ni_name:15s}) tp=02 val={val}")
        else:
            print(f"  0x{rp:x}  ni={ni:3d}({ni_name:15s}) tp=0x{tp:02x} val=0x{val:08x}")
