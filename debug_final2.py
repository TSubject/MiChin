import struct, sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

with open("dist/replays/TEST/0001.wrpl", "rb") as f:
    data = f.read()

name_table_start = data.index(b"timePlayed\x00")

# name table parsing
strings = []
pos = name_table_start
while pos - name_table_start < 3500:
    nxt = data.find(b"\x00", pos)
    if nxt == -1: break
    raw = data[pos:nxt]
    strings.append((pos - name_table_start, raw))
    pos = nxt + 1

def get_str(idx):
    if idx < len(strings):
        return strings[idx][1].decode("utf-8", errors="replace")
    return f"?str{idx}"

# find userId records
uid_pattern = re.compile(b"\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80")
uid_positions = [(m.start(), m.group(1)[0]) for m in uid_pattern.finditer(data)]
uid_positions.sort()
uid_positions.append((len(data), 0))
print(f"Found {len(uid_positions)-1} userId records")
print(f"name_table_start={name_table_start:#x}")

def read_record(pos):
    ni = struct.unpack_from("<I", data, pos)[0] & 0x00FFFFFF
    tp = data[pos + 3]
    val = struct.unpack_from("<I", data, pos + 4)[0]
    return ni, tp, val

def str_at_offset(byte_offset):
    p = name_table_start + byte_offset
    if p < 0 or p >= len(data): return b"", ""
    nul = data.find(b"\x00", p, p + 200)
    raw = data[p:nul] if nul != -1 else b""
    return raw, raw.decode("utf-8", errors="replace")

def clean_utf8(raw):
    for i in range(len(raw)):
        chunk = raw[i:]
        try:
            s = chunk.decode("utf-8")
            if s and s[0] >= " ": return s
        except: pass
    return raw.decode("utf-8", errors="replace")

players = []
for idx in range(len(uid_positions) - 1):
    block_start = uid_positions[idx][0]
    block_end   = uid_positions[idx + 1][0]
    uid_str_idx = uid_positions[idx][1]
    uid_val     = get_str(uid_str_idx)
    fields = {}
    for rp in range(block_start, min(block_end, block_start + 256), 8):
        if rp + 8 > len(data): break
        ni, tp, val = read_record(rp)
        if ni not in fields:
            fields[ni] = (tp, val)
    p = {"uid": uid_val, "fields": fields, "block_start": block_start}
    for ni_code, key in [(5,"kills"),(14,"deaths"),(17,"score"),(13,"assists"),(0x23,"team")]:
        p[key] = fields.get(ni_code, (0, 0))[1]
    for ni_code, key in [(3,"name_val"),(4,"clan_val")]:
        if ni_code in fields:
            tp, val = fields[ni_code]
            p[key] = val if tp == 0x01 else None
        else:
            p[key] = None
    players.append(p)

print("\n=== Player blocks ===")
for p in players:
    print(f"\nUID={p[\"uid\"]:15s}  team={p.get(\"team\",0)}  kills={p.get(\"kills\",0)}  deaths={p.get(\"deaths\",0)}  score={p.get(\"score\",0)}")
    nv = p.get("name_val")
    cv = p.get("clan_val")
    
    # base=467 for name
    if isinstance(nv, int):
        raw467, s467 = str_at_offset(467 + nv)
        clean_name = clean_utf8(raw467) if raw467 else ""
        print(f"  name_val={nv}  base=467 -> offset={467+nv}  \"{clean_name}\"")
    
    # various bases for clan
    if isinstance(cv, int):
        for base in [467, 480, 490, 498, 502]:
            rawc, sc = str_at_offset(base + cv)
            cc = clean_utf8(rawc) if rawc else ""
            print(f"  clan_val={cv}  base={base} -> offset={base+cv}  \"{cc}\"")
        print()

name_vals = [p.get("name_val") for p in players if isinstance(p.get("name_val"), int)]
print(f"\nname_vals: {name_vals}")
print(f"diffs:     {[name_vals[i+1]-name_vals[i] for i in range(len(name_vals)-1)]}")

print("\n=== strings [50..73] with byte_offsets ===")
for i in range(50, 74):
    if i < len(strings):
        bo, raw = strings[i]
        disp = raw.decode("utf-8", errors="replace")[:40]
        print(f"  [{i:3d}] byte_off={bo:5d}  len={len(raw):3d}  {disp!r}")
