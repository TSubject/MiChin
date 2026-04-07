import re, struct, sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

name_table_start = data.index(b'timePlayed\x00')

# 이름 테이블 끝 위치 찾기 (germ_radpanzer_90 이후)
end_marker = data.index(b'germ_radpanzer_90\x00', name_table_start)
name_table_end = end_marker + len('germ_radpanzer_90\x00')
# 패딩 null 제거
while name_table_end < len(data) and data[name_table_end] == 0:
    name_table_end += 1
names_size = name_table_end - name_table_start - (4 if name_table_end - (end_marker + 18) == 4 else 0)
names_size = name_table_end - name_table_start

print(f'name table: {name_table_start:#08x} ~ {name_table_end:#08x}, size={names_size} (={names_size:#06x})')
print(f'Searching for names_size ({names_size:04x}) in header...')

# BLK slim header search: [param_count: 2][block_count: 2][names_size: 2][data_size: 4] = 10 bytes
# before name table
search_area = data[max(0, name_table_start - 200) : name_table_start]
for i in range(len(search_area) - 2):
    val2 = struct.unpack_from('<H', search_area, i)[0]
    if val2 == names_size or val2 == names_size - 1 or val2 == names_size + 1:
        base = name_table_start - 200 + i
        # print context
        ctx = data[base-8:base+16]
        h = ' '.join(f'{b:02x}' for b in ctx)
        print(f'  {base:#08x}: found {val2} -> {h}')

print()

# BLK 헤더에서 names_size 4bytes 탐색
ns_le = names_size.to_bytes(4, 'little')
for m in re.finditer(re.escape(ns_le), data[max(0, name_table_start - 2000) : name_table_start + 100]):
    base = name_table_start - 2000 + m.start()
    ctx = data[max(0, base-16):base+20]
    h = ' '.join(f'{b:02x}' for b in ctx)
    print(f'  4byte match at {base:#08x}: {h}')

# Try: look for the BLK block by scanning backwards from name_table_start
# looking for [param_count: 2 bytes][block_count: 2 bytes][names_size: 4 bytes]
print()
print('=== BLK slim header scan ===')
for i in range(name_table_start - 1, max(name_table_start - 512, 0), -1):
    ns_candidate = struct.unpack_from('<I', data, i)[0]
    if ns_candidate == names_size:
        base = i
        ctx = data[max(0, base-8):base+20]
        h = ' '.join(f'{b:02x}' for b in ctx)
        pc = struct.unpack_from('<H', data, base-4)[0] if base >= 4 else 0
        bc = struct.unpack_from('<H', data, base-2)[0] if base >= 2 else 0
        print(f'  names_size match at {base:#08x}: pc={pc} bc={bc} -> {h}')

# Also check: what's the 10 bytes right before the name table
print()
pre = data[name_table_start - 16 : name_table_start]
h = ' '.join(f'{b:02x}' for b in pre)
print(f'16 bytes before name table: {h}')
