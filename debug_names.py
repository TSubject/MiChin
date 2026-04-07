"""
이름 파싱 진단: 실제 바이너리에서 특정 이름 검색 후 코드가 읽는 위치와 비교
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

# timePlayed + userId 모두 있는 파일 찾기
uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
data = None
blk_file = None
for path in files:
    with open(path, 'rb') as f:
        d = f.read()
    if b'timePlayed\x00' in d and uid_pattern.search(d):
        data = d
        blk_file = path
        break

print(f"BLK file: {blk_file}")

name_table_start = data.index(b'timePlayed\x00')
print(f"name_table_start = 0x{name_table_start:x}")

# strings[] 빌드
strings = []
pos = name_table_start
while pos - name_table_start < 4000:
    nxt = data.find(b'\x00', pos)
    if nxt == -1:
        break
    strings.append((pos - name_table_start, data[pos:nxt]))
    pos = nxt + 1

print(f"strings[] count = {len(strings)}")
print()

# 처음 60개 strings 출력
for i, (off, raw) in enumerate(strings[:60]):
    try:
        s = raw.decode('utf-8', errors='replace')
    except:
        s = repr(raw)
    print(f"  strings[{i:2d}] off={off:5d} raw_first={raw[:1].hex() if raw else 'empty':4s}  '{s[:60]}'")

print()

# strings[53] 분석
if len(strings) > 53:
    bo_53, raw_53 = strings[53]
    print(f"strings[53]: bo={bo_53}, raw_first_byte=0x{raw_53[0]:02x} if raw else N/A")
    base = bo_53 + 5 if (raw_53 and raw_53[0] == 0x6c) else bo_53
    print(f"base = {base}")
    print()

    # base 위치 주변 20바이트 출력
    abs_base = name_table_start + base
    print(f"Data at base (abs=0x{abs_base:x}):")
    chunk = data[abs_base:abs_base+80]
    print('  hex:', chunk.hex(' '))
    print('  txt:', chunk.decode('utf-8', errors='replace').replace('\x00','·'))

print()
print("=== 파일 내 'Steel', 'Guard', 'Pixy', 'Solo' 검색 ===")
for name in [b'Steel', b'Guard', b'Pixy', b'Solo', b'\xea\xb3\xb5', b'\xb0\x80']:  # 마지막 두 건 한글
    idx = data.find(name)
    if idx != -1:
        print(f"  '{name}' found at 0x{idx:x}")
        # 주변 30바이트
        ctx = data[max(0,idx-10):idx+30]
        try:
            txt = ctx.decode('utf-8', errors='replace').replace('\x00','·')
        except:
            txt = repr(ctx)
        print(f"    context: {ctx.hex(' ')}")
        print(f"    decoded: {txt}")
    else:
        print(f"  '{name}' NOT FOUND")

print()
print("=== 모든 파일에서 'Steel' 검색 ===")
for path in files:
    with open(path,'rb') as f:
        d = f.read()
    idx = d.find(b'Steel')
    if idx != -1:
        ctx = d[max(0,idx-5):idx+20]
        print(f"  {os.path.basename(path)}: 0x{idx:x}  {ctx.decode('utf-8','replace').replace(chr(0),'·')}")
