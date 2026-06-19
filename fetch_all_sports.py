"""
🏆 每週賽程總覽 - MLB + VNL排球 + LOL MSI
整合三個資料來源，一次顯示所有比賽

使用方式: python fetch_all_sports.py
⚠️ 請先分別測試三個獨立腳本確認都能正常運作:
   1. python fetch_mlb.py
   2. python fetch_vnl.py
   3. python fetch_lol_msi.py
"""
from datetime import datetime
import io
import sys

# Windows 終端 UTF-8 輸出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from fetch_mlb import get_mlb_schedule
from fetch_vnl import get_vnl_schedule
from fetch_lol_msi import get_lol_msi_schedule


def print_header(start: str, end: str):
    print()
    print("╔" + "═" * 62 + "╗")
    print("║" + "🏆 每週運動賽程總覽".center(52) + "║")
    print("║" + f"📅 {start} ~ {end}".center(56) + "║")
    print("║" + "所有時間為台灣時間 (UTC+8)".center(46) + "║")
    print("╚" + "═" * 62 + "╝")


def print_section(title: str, emoji: str):
    print()
    print(f"┌{'─'*62}┐")
    print(f"│ {emoji} {title}")
    print(f"└{'─'*62}┘")


def main():
    now = datetime.now()

    # ===== 1. MLB =====
    print("\n⏳ 正在抓取 MLB 賽程...")
    try:
        mlb_start, mlb_end, mlb_games = get_mlb_schedule()
    except Exception as e:
        print(f"  ❌ MLB 抓取失敗: {e}")
        mlb_start, mlb_end, mlb_games = "", "", {}

    # ===== 2. VNL =====
    print("⏳ 正在抓取 VNL 排球賽程...")
    try:
        vnl_start, vnl_end, vnl_games = get_vnl_schedule()
    except Exception as e:
        print(f"  ❌ VNL 抓取失敗: {e}")
        vnl_start, vnl_end, vnl_games = "", "", {}

    # ===== 3. LOL MSI =====
    print("⏳ 正在抓取 LOL MSI 賽程...")
    try:
        msi_start, msi_end, msi_games = get_lol_msi_schedule()
    except Exception as e:
        print(f"  ❌ LOL MSI 抓取失敗: {e}")
        msi_start, msi_end, msi_games = "", "", {}

    # ===== 輸出 =====
    start = mlb_start or vnl_start or msi_start
    end = mlb_end or vnl_end or msi_end
    print_header(start, end)

    # --- MLB ---
    print_section("MLB 棒球", "⚾")
    total_mlb = 0
    for team_name, games in mlb_games.items():
        is_teng = "鄧愷威" in team_name or "Teng" in team_name
        print(f"\n  🔹 {team_name}")
        if is_teng:
            print(f"     🔍 僅顯示鄧愷威出賽/預定先發場次")
        if not games:
            if is_teng:
                print("     本週無出賽/預定先發")
            else:
                print("     本週無賽程")
            continue
        for g in games:
            if is_teng:
                role = f"[{g.get('role', '')}]" if g.get('role') else ""
                line = f"     {g['time']}  vs {g['opponent']}  ({g['location']}"
                if g.get('venue'):
                    line += f" @ {g['venue']}"
                line += f")  {role} {g['status']}{g.get('score', '')}"
                print(line)
                if g.get('pitching_line'):
                    print(f"       📊 投球: {g['pitching_line']}")
            else:
                print(
                    f"     {g['time']}  "
                    f"vs {g['opponent']}  "
                    f"({g['location']} @ {g['venue']})  "
                    f"{g['status']}{g['score']}"
                )
        total_mlb += len(games)

    # --- VNL ---
    print_section("VNL 排球國家聯賽", "🏐")
    total_vnl = 0
    for league_name, games in vnl_games.items():
        short = "男排" if "Men" in league_name or "男" in league_name else "女排"
        print(f"\n  🔹 {short} ({league_name})")
        if not games:
            print("     本週無賽程")
            continue
        for g in games:
            print(
                f"     {g['time']}  "
                f"{g['home']} vs {g['away']}{g['score']}  "
                f"(R{g['round']} @ {g['location']})  "
                f"{g['status']}"
            )
        total_vnl += len(games)

    # --- LOL MSI ---
    print_section("LOL MSI 2026 英雄聯盟季中邀請賽", "🎮")
    total_msi = 0
    for event_name, games in msi_games.items():
        if not games:
            msi_date = datetime.strptime("2026-06-28", "%Y-%m-%d")
            if now < msi_date:
                days_left = (msi_date - now).days
                print(f"  本週無比賽 (MSI 尚未開始，倒數 {days_left} 天)")
                print(f"  📍 韓國大田 Daejeon Convention Center Ⅱ")
                print(f"  📅 賽事日期: 2026/06/28 ~ 2026/07/12")
                print(f"  Play-In: 06/28 ~ 07/01 | Bracket: 07/03 ~ 07/12")
            else:
                print("  本週無比賽")
            continue
        for g in games:
            print(
                f"  {g['time']}  "
                f"{g['team_left']} {g['score']} {g['team_right']}  "
                f"({g['stage']} - {g['round']})"
            )
        total_msi += len(games)

    # --- 統計 ---
    total = total_mlb + total_vnl + total_msi
    print()
    print("╔" + "═" * 62 + "╗")
    print(f"║  📊 本週賽事統計".ljust(61) + "║")
    print(f"║     ⚾ MLB: {total_mlb} 場".ljust(61) + "║")
    print(f"║     🏐 VNL: {total_vnl} 場".ljust(61) + "║")
    print(f"║     🎮 MSI: {total_msi} 場".ljust(61) + "║")
    print(f"║     📋 總計: {total} 場".ljust(61) + "║")
    print("╚" + "═" * 62 + "╝")
    print()


if __name__ == "__main__":
    main()
