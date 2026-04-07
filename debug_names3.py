"""name_pool 구조 확인 및 이름-클랜 매핑 진단"""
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

print("name_pool 문자열 목록 (base=" + str(base) + "):")
p = nts + base
i = 0
while i < 40:
    nxt = data.find(b'\x00', p, p + 200)
    if nxt == -1:
        break
    s = data[p:nxt]
    off = p - nts - base
    dec = s.decode('utf-8', 'replace')
    print("  [" + str(i).zfill(2) + "] off=" + str(off).rjust(3) + "  len=" + str(len(s)) + "\t" + dec)
    p = nxt + 1
    i += 1

print()
print("=== BLK 레코드: name_val -> 읽은 값 ===")

def get_global_str(idx):
    return strings[idx][1].decode('utf-8', 'replace') if 0 <= idx < len(strings) else '?'

def string_at_full(byte_off_from_nt):
    """null byte 역행으로 문자열 전체 시작 찾기"""
    p = nts + byte_off_from_nt
    if p <= 0 or p >= len(data):
        return '[OOB]'
    # UTF-8 continuation byte 보정
    while p > nts and 0x80 <= data[p] <= 0xBF:
        p -= 1
    # 이전 null byte까지 역행
    while p > nts and data[p - 1] != 0:
        p -= 1
    nul = data.find(b'\x00', p, p + 200)
    return (data[p:nul] if nul != -1 else b'').decode('utf-8', 'replace')

uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))

for idx in range(len(uid_positions) - 1):
    bs = uid_positions[idx][0]
    be = uid_positions[idx + 1][0]
    uid = get_global_str(uid_positions[idx][1])

    fields = {}
    for rp in range(bs, min(be, bs + 256), 8):
        if rp + 8 > len(data):
            break
        ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
        tp  = data[rp + 3]
        val = struct.unpack_from('<I', data, rp + 4)[0]
        if ni not in fields:
            fields[ni] = (tp, val)

    n_tp, n_val = fields.get(3, (0, 0))
    c_tp, c_val = fields.get(4, (0, 0))

    name = string_at_full(base + n_val) if n_tp == 0x01 and not (n_val & 0x80000000) else ''
    clan = string_at_full(base + c_val) if c_tp == 0x01 and not (c_val & 0x80000000) else ''

    print("userId=" + uid.ljust(12) + "  name_off=" + str(n_val).rjust(4) + " name='" + name + "'  clan_off=" + str(c_val).rjust(4) + " clan='" + clan + "'")
