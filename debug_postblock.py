import struct, sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('dist/replays/TEST/0001.wrpl', 'rb') as f:
    data = f.read()

# 마지막 userId 레코드 이후 구간 분석
last_uid_pos = 0x4a3912
# 해당 uid 레코드의 모든 필드 스캔 (최대 40 records × 8 bytes = 320)
end_scan = last_uid_pos + 320
print(f'=== 0x{last_uid_pos:x} ~ 0x{end_scan:x} after last userId record ===')
for i in range(0, end_scan - last_uid_pos, 8):
    p = last_uid_pos + i
    chunk = data[p:p+8]
    ni = struct.unpack_from('<I', data, p)[0] & 0xFFFFFF
    tp = data[p + 3]
    val = struct.unpack_from('<I', data, p + 4)[0]
    h = ' '.join(f'{b:02x}' for b in chunk)
    a = ''.join(chr(b) if 0x20 <= b < 0x7f else '.' for b in chunk)
    print(f'  {p:#08x}: [{h}] ni={ni}({tp:#04x}) val={val}  asc=[{a}]')

# name table 시작 확인
name_table_start = data.index(b'timePlayed\x00')
print(f'\nName table start: {name_table_start:#08x}')

# 0x4a2e00 ~ 0x4a2e40 구간 (binary blocks 시작 직전)
print('\n=== 0x4a2e00 ~ 0x4a2e50 ===')
start = 0x4a2e00
for i in range(0, 0x50, 8):
    p = start + i
    chunk = data[p:p+8]
    ni = struct.unpack_from('<I', data, p)[0] & 0xFFFFFF
    tp = data[p + 3]
    val = struct.unpack_from('<I', data, p + 4)[0]
    h = ' '.join(f'{b:02x}' for b in chunk)
    a = ''.join(chr(b) if 0x20 <= b < 0x7f else '.' for b in chunk)
    
    # name table 기준 value 해석
    name_table_offset = val
    ns = name_table_start + name_table_offset
    if ns < len(data) - 50:
        # 그 위치의 문자열 읽기
        nul = data.find(b'\x00', ns, ns + 100)
        if nul != -1:
            s = data[ns:nul]
            try: s_str = s.decode('utf-8')[:30]
            except: s_str = repr(s[:20])
        else:
            s_str = '?'
    else:
        s_str = '?'
    
    print(f'  {p:#08x}: [{h}] ni={ni} tp={tp:#04x} val={val} -> nt_str=[{s_str}]')
