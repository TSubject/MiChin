import os
import re
import struct
import sys
from datetime import datetime
import json

def parse_replay(folder):
    """
    parse a replay which is stored in a folder
    Assumes "folder" is a directory with replay files 0000.wrpl, 0001.wrpl ...
    """

    replay_files = _get_files(folder)

    # 스폰 이벤트 수집 (슬롯 ID + 차량 정보)
    raw_spawns = []
    for file in replay_files:
        print(f"parsing {file}")
        raw_spawns += _parse_replay_file(file)

    # 슬롯별 차량 집계 (슬롯키 → 차량 목록)
    slot_vehicle_map = {}
    for ev in raw_spawns:
        pid = ev['player_id']
        v   = ev['vehicle']
        slot_vehicle_map.setdefault(pid, {})
        slot_vehicle_map[pid][v] = slot_vehicle_map[pid].get(v, 0) + 1

    # BLK 통계 블록에서 플레이어 정보 추출
    stats = _parse_stats_block(folder)

    # BLK 인덱스 + 1 = 슬롯 번호 (t1_playerNN) 규칙으로 차량 매핑
    # 검증된 사례: 니야니야_교수(idx5)→slot06→zprk_2s6×3, Pzgr_TS(idx6)→slot07→germ_vilkas 등
    for i, s in enumerate(stats):
        slot_key = 't1_player%02d' % (i + 1)
        vehs = slot_vehicle_map.get(slot_key, {})
        s['vehicles'] = [
            {'vehicle': v, 'num_spawns': n}
            for v, n in sorted(vehs.items(), key=lambda x: -x[1])
        ]

    # team01 / team02 구성 (BLK team 필드 기준)
    # 같은 클랜끼리 모이도록 클랜명으로 정렬
    team01, team02 = [], []
    for s in stats:
        userId = s.get('userId', '')
        clan   = s.get('clan', '')

        entry = {
            'player_id': userId,
            'clan':      clan,
            'userId':    userId,
            'kills':     s.get('kills',   0),
            'deaths':    s.get('deaths',  0),
            'score':     s.get('score',   0),
            'assists':   s.get('assists', 0),
            'vehicles':  s.get('vehicles', []),
        }
        if s.get('team') == 2:
            team02.append(entry)
        else:
            team01.append(entry)

    team01.sort(key=lambda x: x['clan'])
    team02.sort(key=lambda x: x['clan'])

    num_players = len(stats) if stats else len(slot_vehicle_map)

    data = _get_metadata(folder)
    data['num_players'] = num_players
    data['team01']      = team01
    data['team02']      = team02

    return data

def _get_text(bstring, letters=None):
    """
    from a binary string, return a text string where only the allowed letters are in
    """

    if letters is None:
        letters = list(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz1234567890-_")

    text = ""
    idx = 0
    while (letter := bstring[idx]) in letters and idx < len(bstring):
        text += chr(letter)
        idx += 1

    return text

def _get_metadata(folder):
    """
    get the metadata from the replay files
    """

    # 0000.wrpl 이 없으면 폴더 내 첫 번째 wrpl 파일을 사용
    default = os.path.join(folder, "0000.wrpl")
    if os.path.exists(default):
        replay_file = default
    else:
        files = _get_files(folder)
        if not files:
            raise FileNotFoundError(f"{folder} 안에 .wrpl 파일이 없습니다.")
        replay_file = files[0]

    with open(replay_file, 'rb') as f:
        replay = f.read()

    dir_letters = list(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz1234567890-_/.")

    # level can be found at the position 0x8 to 0x87
    level = _get_text(replay[0x8:0x88], letters=dir_letters)

    # mission file can be found at position 0x88 to 0x18b
    mission_file = _get_text(replay[0x88:0x18c], letters=dir_letters)

    # mission name can be found at position 0x18c to 0x20b
    mission_name = _get_text(replay[0x18c:0x20c])

    # time of day can be found at position 0x20c to 0x28b
    time_of_day = _get_text(replay[0x20c:0x28c])

    # wheather cna be found at position 0x28c to 0x2af
    weather = _get_text(replay[0x28c:0x2b0])

    # time of battle timestamp (new format uses offset 0x38c)
    time_of_battle_ts = int.from_bytes(replay[0x38c:0x390], byteorder='little')
    time_of_battle = datetime.fromtimestamp(time_of_battle_ts).strftime('%Y-%m-%d %H:%M:%S')

    return {
        "level" : level,
        "mission_file" : mission_file,
        "mission_name" : mission_name,
        "time_of_day" : time_of_day,
        "weather" : weather,
        "time_of_battle_ts" : time_of_battle_ts,
        "time_of_battle" : time_of_battle,
    }


def _get_files(folder):
    """
    get the replay files
    """

    dirfiles = [os.path.join(folder, f) for f in os.listdir(folder)]

    # Currently we are only looking for files like 0000.wrpl, 0001.wrpl ...
    # (this is how https://warthunder.com/en/tournament/replay/ names replays)
    files_match = ".*\d\d\d\d.wrpl$"

    files = sorted([os.path.abspath(f) for f in dirfiles if re.search(files_match, f)])

    return files


def _parse_replay_file(path):
    """
    parse a single replay file and return spawn events (player_id + vehicle).
    Supports the new wrpl format which encodes spawns as:
      [len] [vehicle_name] 0x0d t[12]_playerNN_0
    where vehicle_name may be prefixed with tankModels/ (ground) or bare (aircraft).
    """

    # Pattern: 0x0d + team(1 or 2) + _player + 2-digit slot + _0
    slot_pat = re.compile(b'\x0dt([12])_player(\\d{2})_0')

    # Valid characters that can appear in a vehicle name
    veh_chars = set(b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-')

    with open(path, 'rb') as f:
        replay = f.read()

    players = []

    for m in slot_pat.finditer(replay):
        slot_pos = m.start()   # position of 0x0d length-prefix byte

        # Read vehicle name backwards from slot_pos
        chunk = replay[max(0, slot_pos - 60):slot_pos]
        name_bytes = bytearray()
        for b in reversed(chunk):
            if b in veh_chars:
                name_bytes.insert(0, b)
            else:
                break

        vehicle = name_bytes.decode('ascii', errors='replace')
        if len(vehicle) < 3:
            continue

        # Strip tankModels/ path prefix if present (ground vehicles include it)
        if '/' in vehicle:
            vehicle = vehicle.split('/')[-1]

        team = m.group(1).decode()
        slot_num = m.group(2).decode()
        player_id = f't{team}_player{slot_num}'

        players.append({"player_id": player_id, "vehicle": vehicle})

    return players


def _parse_stats_block(folder):
    """
    이진 BLK matchingInfo 블록에서 플레이어 통계를 추출합니다.
    (userId, team, clan, kills, deaths, score, assists)

    BLK 이진 레코드 형식: [3-byte name_idx LE][1-byte type][4-byte value LE]
    - type 0x01 + 상위 비트(0x80000000) 설정 → global string table index
    - type 0x01 + 상위 비트 없음            → local_pool_base + value 위치의 문자열
    - type 0x02                             → uint32 정수

    로컬 문자열 풀(local_pool_base) 찾는 방법:
      1) 필드명 테이블 끝(= 마지막 ASCII-only 문자열 null 다음) 위치를 구한다.
      2) 그 이후로 유효한 UTF-8 printable 문자열이 시작되는 첫 오프셋을 찾는다.
         (BLK 포맷은 5바이트 서브헤더를 가짐)
      3) 그 절대 위치가 local_pool_base.
    """
    files = _get_files(folder)
    if not files:
        return []

    # timePlayed와 userId 이진 레코드를 모두 포함하는 파일 찾기
    uid_pattern = re.compile(b'\x15\x00\x00\x01([\x00-\xff])\x00\x00\x80')
    data = None
    for path in files:
        with open(path, 'rb') as f:
            d = f.read()
        if b'timePlayed\x00' in d and uid_pattern.search(d):
            data = d
            break

    if data is None:
        return []

    name_table_start = data.index(b'timePlayed\x00')

    # name table 파싱 (null 종료 문자열 배열)
    strings = []  # (byte_offset_from_nt_start, raw_bytes)
    pos = name_table_start
    while pos - name_table_start < 6000:
        nxt = data.find(b'\x00', pos)
        if nxt == -1:
            break
        strings.append((pos - name_table_start, data[pos:nxt]))
        pos = nxt + 1

    def get_global_str(idx):
        if 0 <= idx < len(strings):
            return strings[idx][1].decode('utf-8', errors='replace')
        return ''

    # ── local_pool_base 계산 (완전 초기화된 방법) ──────────────────────────
    #
    # 1) 필드명(ASCII only) 구역이 끝나는 위치를 찾는다.
    #    strings[]를 순서대로 보다가 non-ASCII 바이트를 포함하는 첫 항목 = 데이터 구역 시작.
    pool_data_off = None
    for off, raw in strings:
        if any(b > 0x7E for b in raw):  # non-ASCII 바이트 포함 = 데이터 구역
            pool_data_off = off
            break
    if pool_data_off is None:
        return []

    # 2) pool_data_off 위치부터 한 바이트씩 이동하면서
    #    '모든 문자가 printable인 UTF-8 문자열'이 시작되는 첫 위치를 local_pool_base로 삼는다.
    local_pool_base = None
    for skip in range(16):
        p = name_table_start + pool_data_off + skip
        nul = data.find(b'\x00', p, p + 200)
        if nul == -1:
            break
        candidate = data[p:nul]
        if not candidate:
            continue
        try:
            decoded = candidate.decode('utf-8', 'strict')
        except UnicodeDecodeError:
            continue
        # 모든 코드포인트가 printable (공백 포함, 제어문자 제외)
        if all(c >= ' ' for c in decoded):
            local_pool_base = p  # 절대 위치
            break

    if local_pool_base is None:
        return []

    def clan_str_at(val):
        """local_pool_base + val 위치에서 null까지 직접 읽기 (역행 없음)"""
        p = local_pool_base + val
        if p < 0 or p >= len(data):
            return ''
        nul = data.find(b'\x00', p, p + 200)
        raw = data[p:nul] if nul != -1 else b''
        result = raw.decode('utf-8', errors='replace')
        # 결과가 printable인지 최소 검증
        if result and all(c >= ' ' for c in result):
            return result
        return ''
    # ─────────────────────────────────────────────────────────────────────

    # userId 레코드 위치 목록
    uid_matches = list(uid_pattern.finditer(data))
    uid_positions = [(m.start(), m.group(1)[0]) for m in uid_matches]
    uid_positions.sort()
    uid_positions.append((len(data), 0))  # sentinel

    players = []
    for idx in range(len(uid_positions) - 1):
        block_start = uid_positions[idx][0]
        block_end   = uid_positions[idx + 1][0]
        uid_str_idx = uid_positions[idx][1]
        uid         = get_global_str(uid_str_idx)

        # 블록 내 모든 레코드 스캔 (최대 256바이트 = 32 레코드)
        # 256으로 제한하는 이유: 마지막 플레이어 이후의 외부 BLK 레코드와 혼용 방지
        fields = {}
        scan_end = min(block_end, block_start + 256)
        for rp in range(block_start, scan_end, 8):
            if rp + 8 > len(data):
                break
            ni  = struct.unpack_from('<I', data, rp)[0] & 0x00FFFFFF
            tp  = data[rp + 3]
            val = struct.unpack_from('<I', data, rp + 4)[0]
            if ni not in fields:
                fields[ni] = (tp, val)

        # 필드 추출
        kills   = fields.get(5,    (0, 0))[1]
        deaths  = fields.get(14,   (0, 0))[1]
        score   = fields.get(17,   (0, 0))[1]
        assists = fields.get(13,   (0, 0))[1]
        team    = fields.get(0x23, (0, 0))[1]   # 0x23=35="team"

        clan = ''
        if 4 in fields:   # ni=4="clanTag"
            tp_v, clan_val = fields[4]
            if tp_v == 0x01:
                if clan_val & 0x80000000:
                    # GLOBAL ref: strings table index
                    clan = get_global_str(clan_val & 0x7FFFFFFF)
                else:
                    # LOCAL ref: local_pool_base + val
                    clan = clan_str_at(clan_val)

        players.append({
            'userId':  uid,
            'team':    team,
            'clan':    clan,
            'kills':   kills,
            'deaths':  deaths,
            'score':   score,
            'assists': assists,
        })

    return players


def main():

    # if we have an argument, use this as path, otherwise use current folder
    try:
        folder = os.path.abspath(sys.argv[1])
    except:
        folder = os.getcwd()

    print(f"parsing replay in {folder}")

    data = parse_replay(folder)

    print()
    print(json.dumps(data, indent=4))

if __name__ == "__main__":
    main()