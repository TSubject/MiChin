"""클랜 오프셋에서 실제로 무슨 바이트가 있는지 확인"""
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
strings = []
pos = nts
while pos - nts < 5000:
    nxt = data.find(b'\x00', pos)
    if nxt == -1:
        break
    strings.append((pos - nts, data[pos:nxt]))
    pos = nxt + 1

bo_53, raw_53 = strings[53]
base = bo_53 + 5 if (raw_53 and raw_53[0] == 0x6c) else bo_53

abs_base = nts + base

# clan_off=12, clan_off=35 에서 앞뒤 바이트 상세 분석
for clan_off in [0, 12, 35]:
    p = abs_base + clan_off
    # 주변 10바이트 raw
    chunk = data[max(0, p-2):p+20]
    print("clan_off=" + str(clan_off) + "  abs=0x" + hex(p) + ":")
    print("  hex: " + chunk.hex(' '))
    print("  txt: " + chunk.decode('utf-8', 'replace').replace('\x00', '·'))
    # 이 위치에서 앞으로 읽기 (역행 없이)
    nxt = data.find(b'\x00', p, p + 30)
    forward = (data[p:nxt] if nxt != -1 else b'').decode('utf-8', 'replace')
    print("  forward read: '" + forward + "'")
    print()

# name_pool 전체에서 '7494', 'ada_' 검색
print("=== name_pool 안에서 '7494', 'ada_', '7494' 검색 ===")
pool_start = abs_base
pool_data = data[pool_start:pool_start+600]

for target in [b'7494', b'ada_', b'Vladlen']:
    idx = 0
    while True:
        pos2 = pool_data.find(target, idx)
        if pos2 == -1:
            break
        ctx = pool_data[max(0,pos2-3):pos2+15]
        print("  '" + target.decode() + "' at pool_off=" + str(pos2) + "  ctx: " + ctx.decode('utf-8','replace').replace('\x00','·'))
        idx = pos2 + 1

print()
# strings[] 안에서 7494, ada_ 있는지
print("=== strings[] 안에서 '7494', 'ada_' 검색 ===")
for i, (off, raw) in enumerate(strings):
    dec = raw.decode('utf-8','replace')
    if '7494' in dec or 'ada_' in dec:
        print("  strings[" + str(i) + "] off=" + str(off) + " '" + dec + "'")
