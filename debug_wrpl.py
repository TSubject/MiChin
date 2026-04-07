import re, os

folder = r'C:\Users\dltjs\OneDrive\바탕 화면\warthunder-replay-parser-main\dist\replays\TEST'

magic = re.compile(b'\x01\x20\x01')
letters = list(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz1234567890-_")

def get_text(bstring):
    text = ""
    idx = 0
    while idx < len(bstring) and (letter := bstring[idx]) in letters:
        text += chr(letter)
        idx += 1
    return text

print("=== 파일별 매직 바이트 개수 ===")
for fname in sorted(os.listdir(folder)):
    path = os.path.join(folder, fname)
    with open(path, 'rb') as f:
        data = f.read()
    matches = list(magic.finditer(data))
    print(f"{fname}: 크기={len(data):,}  매직 개수={len(matches)}")
    # 처음 3개 매직 위치에서 차량명 추출 시도
    for m in matches[:3]:
        vehicle = get_text(data[m.start()+4 : m.start()+64])
        pid = data[m.start()-4] if m.start() >= 4 else '?'
        if len(vehicle) > 2:
            print(f"  pos={m.start():#x}  player_id={pid}  vehicle={vehicle}")

print()
print("=== 0000.wrpl 메타데이터 오프셋 분석 ===")
with open(os.path.join(folder, '0000.wrpl'), 'rb') as f:
    d = f.read()

print(f"파일 크기: {len(d):,} bytes")
print(f"0x388~0x38b: {d[0x388:0x38c].hex()} = {int.from_bytes(d[0x388:0x38c], 'little')}")
print(f"0x08~0x87 (level): {d[0x8:0x50]}")

# 파일 앞부분 헥스 덤프
print("\n=== 0000.wrpl 앞 32바이트 헥스 ===")
print(' '.join(f'{b:02x}' for b in d[:32]))
