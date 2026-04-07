"""
War Thunder Replay Pipeline
============================
스크래핑 → 다운로드 → 파싱을 한 번에 자동으로 실행합니다.

사용법:
    python pipeline.py [옵션]

옵션:
    --pages   <n>       스크래핑할 페이지 수 (기본값: 1)
    --out-dir <경로>    리플레이 파일을 저장할 폴더 (기본값: ./replays)
    --output  <파일>    결과를 저장할 JSON 파일 (기본값: results.json)
    --ids     <id,...>  스크래핑 없이 특정 리플레이 ID만 처리 (쉼표 구분)
    --parse-only        다운로드 없이 out-dir 안의 폴더만 파싱

예시:
    # 1페이지 스크래핑 후 전부 다운로드·파싱
    python pipeline.py

    # 3페이지 스크래핑, 저장 폴더 지정
    python pipeline.py --pages 3 --out-dir D:/replays

    # 특정 ID 2개만 다운로드·파싱
    python pipeline.py --ids 005569aa001501ca,005569aa001501cb

    # 이미 다운로드된 폴더만 파싱
    python pipeline.py --parse-only --out-dir D:/replays
"""

import argparse
import json
import os
import sys

import replays_scraper
import download_replay
import parse_replay


# ─────────────────────────────────────────────
# 헬퍼
# ─────────────────────────────────────────────

def _load_cookies(cookie_file="auth_cookie.json"):
    if not os.path.exists(cookie_file):
        print(f"\n[안내] {cookie_file} 파일이 없습니다.")
        print()
        print("  ── 쿠키 얻는 방법 ──────────────────────────────────────")
        print("  1. Chrome/Edge에서 https://warthunder.com 로그인")
        print("  2. F12 → [Application] 탭 → [Cookies] → [warthunder.com]")
        print("  3. 아래 쿠키 값들을 복사하세요:")
        print("     · identity_sid  (필수)")
        print("     · gj_auth_token (있으면 함께 입력)")
        print("  ────────────────────────────────────────────────────────")
        print()

        cookies = {}

        sid = input("  identity_sid 값: ").strip()
        if not sid:
            print("[오류] identity_sid를 입력하지 않았습니다.")
            sys.exit(1)
        cookies["identity_sid"] = sid

        gj = input("  gj_auth_token 값 (없으면 엔터): ").strip()
        if gj:
            cookies["gj_auth_token"] = gj

        # 다음 실행 시 재사용할 수 있도록 파일 저장
        with open(cookie_file, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=4)
        print(f"\n  → {cookie_file} 에 저장했습니다. 다음 실행부터는 자동으로 사용됩니다.")
        return cookies

    with open(cookie_file, encoding="utf-8") as f:
        return json.load(f)


def _is_downloaded(replay_id_hex, out_dir):
    """해당 리플레이 폴더가 이미 존재하고 .wrpl 파일이 하나 이상 있으면 True"""
    folder = os.path.join(out_dir, replay_id_hex)
    if not os.path.isdir(folder):
        return False
    return any(f.endswith(".wrpl") for f in os.listdir(folder))


def _replay_folders(out_dir):
    """out_dir 안에서 .wrpl 파일을 포함하는 폴더 목록을 반환.
    하위 폴더가 없고 out_dir 바로 아래에 .wrpl 파일이 있으면 out_dir 자체를 반환."""
    if not os.path.isdir(out_dir):
        return []

    entries = os.listdir(out_dir)

    # 하위 폴더 중 .wrpl 포함하는 것
    folders = []
    for name in sorted(entries):
        path = os.path.join(out_dir, name)
        if os.path.isdir(path) and any(f.endswith(".wrpl") for f in os.listdir(path)):
            folders.append(path)

    # 하위 폴더가 없고 out_dir 자체에 .wrpl 이 있으면 out_dir 을 직접 파싱
    if not folders and any(f.endswith(".wrpl") for f in entries):
        folders.append(out_dir)

    return folders


# ─────────────────────────────────────────────
# 단계별 함수
# ─────────────────────────────────────────────

def step_scrape(num_pages, cookies):
    """리플레이 목록 페이지를 스크래핑해서 replays 리스트를 반환"""
    print(f"\n[1단계] 리플레이 목록 스크래핑 ({num_pages}페이지)...")
    replays = replays_scraper.scrape_replays(cookies, num_pages=num_pages)

    if not replays:
        print()
        print("  ┌─────────────────────────────────────────────────────────┐")
        print("  │  리플레이를 찾을 수 없습니다. 쿠키가 만료됐을 수 있습니다.  │")
        print("  ├─────────────────────────────────────────────────────────┤")
        print("  │  해결 방법:                                               │")
        print("  │  1. Chrome/Edge에서 warthunder.com 에 로그인              │")
        print("  │  2. https://warthunder.com/en/tournament/replay/ 접속    │")
        print("  │     (리플레이 목록이 실제로 보여야 합니다)                  │")
        print("  │  3. F12 → Application → Cookies → warthunder.com        │")
        print("  │  4. identity_sid 값 복사 → auth_cookie.json 삭제 후      │")
        print("  │     다시 실행하면 새로 입력창이 뜹니다                     │")
        print("  └─────────────────────────────────────────────────────────┘")

    print(f"  → {len(replays)}개 리플레이 발견")
    return replays


def step_download(replay_ids, out_dir, cookies=None):
    """
    replay_ids: hex 또는 decimal ID 문자열 리스트
    이미 다운로드된 폴더는 건너뜁니다.
    """
    os.makedirs(out_dir, exist_ok=True)

    print(f"\n[2단계] 리플레이 다운로드 → {out_dir}")
    results = {}
    for i, rid in enumerate(replay_ids, 1):
        hex_id = download_replay._get_hex_id(rid)
        if _is_downloaded(hex_id, out_dir):
            print(f"  [{i}/{len(replay_ids)}] {hex_id} — 이미 다운로드됨, 건너뜀")
            results[hex_id] = os.path.join(out_dir, hex_id)
            continue

        print(f"  [{i}/{len(replay_ids)}] {hex_id} 다운로드 중...")
        store_path = os.path.join(out_dir, hex_id)
        try:
            num_parts = download_replay.download_replay(rid, store_path=store_path)
            print(f"    → {num_parts}개 파트 저장 완료")
            results[hex_id] = store_path
        except Exception as e:
            print(f"    [경고] 다운로드 실패: {e}")
            results[hex_id] = None

    return results


def step_parse(folders_map):
    """
    folders_map: {hex_id: folder_path} 또는 folder_path 의 리스트
    각 폴더를 파싱해서 {hex_id: parsed_data} 딕셔너리를 반환
    """
    # 리스트 형태면 딕셔너리로 변환
    if isinstance(folders_map, list):
        folders_map = {os.path.basename(p): p for p in folders_map}

    print(f"\n[3단계] 리플레이 파싱 ({len(folders_map)}개)...")
    parsed = {}
    for i, (hex_id, folder) in enumerate(folders_map.items(), 1):
        if folder is None or not os.path.isdir(folder):
            print(f"  [{i}/{len(folders_map)}] {hex_id} — 폴더 없음, 건너뜀")
            continue

        print(f"  [{i}/{len(folders_map)}] {hex_id} 파싱 중...")
        try:
            data = parse_replay.parse_replay(folder)
            data["replay_id"] = hex_id
            parsed[hex_id] = data
            t1 = data.get('team01', [])
            t2 = data.get('team02', [])
            print(f"    → 총 {data.get('num_players', '?')}명  "
                  f"(팀01: {len(t1)}명 / 팀02: {len(t2)}명)  "
                  f"미션: {data.get('mission_name', '?')}")

            for team_label, team_players in (('01', t1), ('02', t2)):
                if not team_players:
                    continue
                # 팀의 대표 클랜 이름 (가장 많은 클랜)
                clan_counts = {}
                for p in team_players:
                    c = p.get('clan', '')
                    if c:
                        clan_counts[c] = clan_counts.get(c, 0) + 1
                dominant = max(clan_counts, key=clan_counts.get) if clan_counts else ''
                clan_label = ' (' + dominant + ')' if dominant else ''
                print(f"    ─ 팀 {team_label}{clan_label} ({len(team_players)}명) ─────────")
                for p in team_players:
                    kills  = p.get('kills',  0)
                    deaths = p.get('deaths', 0)
                    score  = p.get('score',  0)
                    clan   = p.get('clan',   '')
                    vehs   = p.get('vehicles', [])
                    veh_str  = ', '.join(v['vehicle'] for v in vehs) if vehs else '-'
                    clan_str = f'  클랜:{clan}' if clan else ''
                    print(f"      {p['player_id']}{clan_str}  K:{kills} D:{deaths} 점수:{score}  [{veh_str}]")
        except Exception as e:
            print(f"    [경고] 파싱 실패: {e}")

    return parsed


def step_merge(scrape_meta, parsed):
    """
    scrape_meta : replays_scraper가 반환한 리스트 [{id, title, ...}, ...]
    parsed      : {hex_id: parse_replay 결과, ...}
    두 데이터를 hex_id 기준으로 합칩니다.
    """
    if not scrape_meta:
        return list(parsed.values())

    meta_by_id = {}
    for r in scrape_meta:
        try:
            hex_id = download_replay._get_hex_id(r["id"])
            meta_by_id[hex_id] = r
        except Exception:
            pass

    merged = []
    for hex_id, data in parsed.items():
        entry = {"replay_id": hex_id}
        if hex_id in meta_by_id:
            entry["meta"] = meta_by_id[hex_id]
        entry.update(data)
        merged.append(entry)

    return merged


# ─────────────────────────────────────────────
# 유틸
# ─────────────────────────────────────────────

def _pause(msg="엔터를 누르면 종료합니다..."):
    """항상 종료 전에 잠깐 멈춰서 내용을 볼 수 있도록 함"""
    try:
        input(f"\n{msg}")
    except Exception:
        pass


def _input_default(prompt, default):
    """입력이 없으면 default 반환"""
    value = input(prompt).strip()
    return value if value else default


def _get_exe_dir():
    """exe 또는 스크립트가 있는 폴더 경로 반환"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# ─────────────────────────────────────────────
# 대화형 모드 (더블클릭 실행 시)
# ─────────────────────────────────────────────

def _interactive_mode():
    exe_dir = _get_exe_dir()

    print("=" * 55)
    print("  War Thunder 리플레이 파이프라인")
    print("=" * 55)
    print()
    print("  [1] 전체 자동 (스크래핑 → 다운로드 → 파싱)")
    print("  [2] 특정 리플레이 ID 지정 (다운로드 → 파싱)")
    print("  [3] 파싱만 (이미 다운로드된 폴더)")
    print()

    choice = input("모드를 선택하세요 (1/2/3): ").strip()

    out_dir = os.path.join(exe_dir, "replays")
    out_dir_input = input(f"저장 폴더 경로 (기본값: {out_dir}): ").strip()
    if out_dir_input:
        out_dir = out_dir_input
    out_dir = os.path.abspath(out_dir)

    output_file = os.path.join(exe_dir, "results.json")
    output_input = input(f"결과 JSON 파일명 (기본값: {output_file}): ").strip()
    if output_input:
        output_file = output_input
    output_file = os.path.abspath(output_file)

    scrape_meta = []

    # ── 모드 1: 전체 자동 ──────────────────────────────
    if choice == "1":
        pages_input = input("스크래핑 페이지 수 (기본값: 1): ").strip()
        pages = int(pages_input) if pages_input.isdigit() else 1

        cookie_file = os.path.join(exe_dir, "auth_cookie.json")

        print()
        cookies = _load_cookies(cookie_file)
        scrape_meta = step_scrape(pages, cookies)

        replay_ids = [r["id"] for r in scrape_meta]
        if not replay_ids:
            print("스크래핑된 리플레이가 없습니다.")
            _pause()
            return

        folders_map = step_download(replay_ids, out_dir, cookies)
        parsed = step_parse(folders_map)

    # ── 모드 2: ID 지정 ────────────────────────────────
    elif choice == "2":
        ids_input = input("리플레이 ID 입력 (쉼표로 구분): ").strip()
        replay_ids = [rid.strip() for rid in ids_input.split(",") if rid.strip()]
        if not replay_ids:
            print("[오류] ID를 입력하지 않았습니다.")
            _pause()
            return

        print()
        folders_map = step_download(replay_ids, out_dir)
        parsed = step_parse(folders_map)

    # ── 모드 3: 파싱만 ────────────────────────────────
    elif choice == "3":
        print()
        folders = _replay_folders(out_dir)
        if not folders:
            print(f"[오류] {out_dir} 안에 파싱할 폴더가 없습니다.")
            _pause()
            return
        parsed = step_parse(folders)

    else:
        print("[오류] 잘못된 선택입니다.")
        _pause()
        return

    # ── 결과 저장 ─────────────────────────────────────
    results = step_merge(scrape_meta, parsed)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4, ensure_ascii=False)

    print(f"\n완료! {len(results)}개 리플레이 결과 → {output_file}")
    _pause("엔터를 누르면 종료합니다...")


# ─────────────────────────────────────────────
# 메인
# ─────────────────────────────────────────────

def main():
    # 인수가 없으면 → 더블클릭으로 실행된 것 → 대화형 메뉴
    if len(sys.argv) == 1:
        try:
            _interactive_mode()
        except Exception as e:
            print(f"\n[오류] {e}")
            _pause("엔터를 누르면 종료합니다...")
        return

    # 인수가 있으면 → 커맨드라인 모드
    parser = argparse.ArgumentParser(
        description="War Thunder 리플레이 파이프라인 (스크래핑 → 다운로드 → 파싱)"
    )
    parser.add_argument("--pages", type=int, default=1, metavar="N",
                        help="스크래핑할 페이지 수 (기본값: 1)")
    parser.add_argument("--out-dir", default="replays", metavar="경로",
                        help="리플레이 파일 저장 폴더 (기본값: ./replays)")
    parser.add_argument("--output", default="results.json", metavar="파일",
                        help="결과 JSON 파일명 (기본값: results.json)")
    parser.add_argument("--ids", default="", metavar="ID,...",
                        help="스크래핑 없이 처리할 리플레이 ID 목록 (쉼표 구분)")
    parser.add_argument("--parse-only", action="store_true",
                        help="다운로드 없이 out-dir 안의 기존 폴더만 파싱")
    parser.add_argument("--cookie-file", default="auth_cookie.json", metavar="파일",
                        help="쿠키 파일 경로 (기본값: auth_cookie.json)")
    args = parser.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    scrape_meta = []

    try:
        # ── parse-only 모드 ──────────────────────────────────
        if args.parse_only:
            print(f"[파싱 전용 모드] {out_dir} 안의 폴더를 파싱합니다.")
            folders = _replay_folders(out_dir)
            if not folders:
                print("  파싱할 폴더가 없습니다.")
                return
            parsed = step_parse(folders)

        # ── 특정 ID 지정 모드 ─────────────────────────────────
        elif args.ids:
            replay_ids = [rid.strip() for rid in args.ids.split(",") if rid.strip()]
            print(f"[ID 지정 모드] {len(replay_ids)}개 리플레이를 처리합니다.")
            folders_map = step_download(replay_ids, out_dir)
            parsed = step_parse(folders_map)

        # ── 전체 자동 모드 ────────────────────────────────────
        else:
            cookies = _load_cookies(args.cookie_file)
            scrape_meta = step_scrape(args.pages, cookies)

            replay_ids = [r["id"] for r in scrape_meta]
            if not replay_ids:
                print("스크래핑된 리플레이가 없습니다.")
                return

            folders_map = step_download(replay_ids, out_dir, cookies)
            parsed = step_parse(folders_map)

        # ── 결과 병합 및 저장 ─────────────────────────────────
        results = step_merge(scrape_meta, parsed)

        output_path = os.path.abspath(args.output)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=4, ensure_ascii=False)

        print(f"\n완료! {len(results)}개 리플레이 결과 → {output_path}")

    except Exception as e:
        print(f"\n[오류] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
