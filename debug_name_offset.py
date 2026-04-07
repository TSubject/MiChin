import re, struct, sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

name_table_start = data.index(b'timePlayed\x00')

# string table 구축
strings = {}
idx = 0
pos = name_table_start
while pos < name_table_start + 15000:
    nul = data.find(b'\x00', pos, name_table_start + 15000)
    if nul == -1: break
    s = data[pos:nul]
    try: decoded = s.decode('utf-8')
    except: decoded = None
    strings[idx] = decoded if decoded is not None else repr(bytes(s[:30]))
    idx += 1
    pos = nul + 1
    if idx > 400: break

print(f'Total strings: {idx}')

# 바이트 오프셋 접근: name_val이 "이름 시작 섹션으로부터의 바이트 오프셋"인지 확인
# 플레이어 이름 시작 위치 찾기 (index 53 또는 이후)
# 플레이어 이름: 인덱스 53~70 (대략)

# string 0~24 까지의 바이트 오프셋 계산
byte_offset = {}
pos = name_table_start
for i in range(400):
    nul = data.find(b'\x00', pos)
    if nul == -1: break
    byte_offset[i] = pos - name_table_start
    pos = nul + 1

# name_val이 byte_offset으로 역산되는지 확인
# userId 레코드에서 추출한 name_val 목록:
name_map = {
    '109653322': 26,
    '109653511': 46,
    '111160162': 86,
    '124522235': 135,
    '126324758': 149,
    '139824635': 165,
    '143534067': 185,
    '173887282': 193,
    '182283418': 207,
    '18429727':  222,
    '26491678':  247,
    '31239738':  259,
    '35318592':  272,
    '38903153':  300,
    '56801060':  307,
    '77636349':  357,
}

# 이름 섹션의 시작 바이트 오프셋 찾기
# 각 name_val + X = byte_offset[name_idx] 인지 체크
# 수식: name_val + offset_base = byte_offset of player name string
# offset_base = byte_offset of player name string - name_val

print('\n=== name_val vs byte_offset 분석 ===')
# 플레이어 이름은 idx 53 (garbage+Betrayer Kharn) ~ 약 70까지
for uid_str, name_val in sorted(name_map.items(), key=lambda x: x[1]):
    # 각 가능한 str_idx에 대해 base offset 계산
    for str_idx in range(50, 80):
        if str_idx not in byte_offset: continue
        base = byte_offset[str_idx] - name_val
        # base가 일관적인 값인지 확인하기 위해 모든 플레이어에 같은 base 적용
        pass

# 통일된 base를 찾기 위해: 각 (uid, name_val)에 대해 가능한 (str_idx, base) 후보
print('\n첫 번째 플레이어 (uid=109653322, name_val=26)의 가능한 매핑:')
for str_idx in range(50, 75):
    if str_idx in byte_offset:
        base = byte_offset[str_idx] - 26
        s = strings.get(str_idx, '??')
        print(f'  str[{str_idx}] @ byte_offset {byte_offset[str_idx]} -> base={base}, string=[{s}]')

print('\n두 번째 플레이어 (uid=109653511, name_val=46)의 가능한 매핑:')
for str_idx in range(50, 75):
    if str_idx in byte_offset:
        base = byte_offset[str_idx] - 46
        s = strings.get(str_idx, '??')
        print(f'  str[{str_idx}] @ byte_offset {byte_offset[str_idx]} -> base={base}, string=[{s}]')

# 두 플레이어에서 공통 base 찾기
print('\n공통 base 후보:')
bases1 = {}
for str_idx in range(50, 75):
    if str_idx in byte_offset:
        base = byte_offset[str_idx] - 26
        bases1[base] = (str_idx, strings.get(str_idx))
bases2 = {}
for str_idx in range(50, 75):
    if str_idx in byte_offset:
        base = byte_offset[str_idx] - 46
        bases2[base] = (str_idx, strings.get(str_idx))
common = set(bases1.keys()) & set(bases2.keys())
for b in sorted(common):
    print(f'  base={b}: p1->str[{bases1[b][0]}]=[{bases1[b][1]}], p2->str[{bases2[b][0]}]=[{bases2[b][1]}]')
