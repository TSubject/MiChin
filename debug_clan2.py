"""
clan_val 원본 바이트 및 전체 BLK 플레이어 레코드 상세 진단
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

def get_global_str(idx):
    return strings[idx][1].decode('utf-8', 'replace') if 0 <= idx < len(strings) else '[OOB:' + str(idx) + ']'

uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))

# ni=4 (clanTag) 레코드 이름 테이블 인덱스 찾기
# strings에서 'clanTag' 문자열의 인덱스를 찾아 ni값 확인
clan_ni = None
for i, (off, raw) in enumerate(strings):
    if raw == b'clanTag':
        clan_ni = i
        print("clanTag 문자열 인덱스: strings[" + str(i) + "] (ni=" + str(i) + ")")
        break
if clan_ni is None:
    print("clanTag 문자열을 strings[]에서 못 찾음; ni=4로 시도")
    clan_ni = 4

print("base=" + str(base) + "  abs_base=0x" + hex(nts + base))
print()

print("=== name_pool에 'ada_', '7494' 독립 항목 존재 여부 ===")
abs_base = nts + base
p = abs_base
for i in range(50):
    nxt = data.find(b'\x00', p, p + 200)
    if nxt == -1: break
    s = data[p:nxt].decode('utf-8', 'replace')
    off = p - abs_base
    if s in ('ada_', '7494', 'DLVS', 'DXDG') or s.startswith('ada') or s == 'ada':
        print("  [" + str(i) + "] off=" + str(off) + " -> '" + s + "'  *** CLAN STANDALONE ***")
    p = nxt + 1
print()

print("=== 각 플레이어 ni=" + str(clan_ni) + " (clanTag) 레코드 raw 바이트 ===")
for idx in range(len(uid_positions) - 1):
    bs = uid_positions[idx][0]
    be = uid_positions[idx + 1][0]
    uid = get_global_str(uid_positions[idx][1])

    fields = {}
    records = []
    for rp in range(bs, min(be, bs + 256), 8):
        if rp + 8 > len(data): break
        raw8 = data[rp:rp+8]
        ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
        tp  = data[rp + 3]
        val = struct.unpack_from('<I', data, rp + 4)[0]
        records.append((ni, tp, val, raw8))
        if ni not in fields:
            fields[ni] = (tp, val, rp, raw8)

    # ni=4 (clanTag) 레코드
    if clan_ni in fields:
        tp, val, rp, raw8 = fields[clan_ni]
        # 실제 가리키는 위치
        abs_target = nts + base + val
        nxt = data.find(b'\x00', abs_target, abs_target + 50)
        forward_str = data[abs_target:nxt].decode('utf-8', 'replace') if nxt != -1 else '?'

        # 앞의 null byte부터 역행 → 전체 문자열
        p2 = abs_target
        while p2 > nts and data[p2-1] != 0: p2 -= 1
        nxt2 = data.find(b'\x00', p2, p2+100)
        parent_str = data[p2:nxt2].decode('utf-8', 'replace') if nxt2 != -1 else '?'

        print("userId=" + uid.ljust(12) +
              "  raw8=" + raw8.hex(' ') +
              "  tp=0x" + format(tp, '02x') +
              "  val=" + str(val) +
              "  target_abs=0x" + format(abs_target, 'x') +
              "  forward='" + forward_str + "'" +
              "  parent_str='" + parent_str + "'")
    else:
        print("userId=" + uid.ljust(12) + "  [ni=" + str(clan_ni) + " 레코드 없음]")

print()
print("=== 'ada_' 바이트 시퀀스 파일 내 검색 ===")
target = b'ada_'
pos2 = 0
count = 0
while count < 10:
    idx2 = data.find(target, pos2)
    if idx2 == -1: break
    ctx = data[max(0,idx2-5):idx2+15]
    # null로 구분된 독립 문자열인지 확인
    is_standalone = (idx2 == 0 or data[idx2-1] == 0) and (data[idx2+4] == 0)
    print("  0x" + hex(idx2) + ": " + ctx.decode('utf-8','replace').replace('\x00','·') +
          (" [독립문자열]" if is_standalone else ""))
    pos2 = idx2 + 1
    count += 1

print()
print("=== strings[]에서 'ada' 포함 항목 ===")
for i, (off, raw) in enumerate(strings):
    dec = raw.decode('utf-8', 'replace')
    if 'ada' in dec.lower():
        print("  strings[" + str(i) + "] off=" + str(off) + " '" + dec + "'")
