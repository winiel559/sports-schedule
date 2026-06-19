"""
MLB 每週賽程抓取 - 太空人鄧愷威出賽場次 & 老虎隊全賽程
資料來源: MLB Stats API (statsapi.mlb.com)
使用方式: python fetch_mlb.py

鄧愷威過濾邏輯:
  - 未來場次: 檢查 probablePitcher (先發投手)
  - 已結束場次: 檢查 gameLog (實際有上場的比賽，含中繼)
"""
import io
import json
import sys
import urllib.request
from datetime import datetime, timedelta

# Windows 終端 UTF-8 輸出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
# 鄧愷威 player ID
TENG_PLAYER_ID = 678906
TENG_NAME = "鄧愷威 Kai-Wei Teng"

# 太空人 team ID (用於抓 probablePitcher)
ASTROS_TEAM_ID = 117

# 老虎隊 team ID (顯示全部賽程)
TIGERS_TEAM_ID = 116

TW_OFFSET = timedelta(hours=8)


def get_week_range():
    """取得本週一到週日的日期範圍"""
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday.strftime("%Y-%m-%d"), sunday.strftime("%Y-%m-%d")


def fetch_json(url: str) -> dict:
    """通用 JSON fetch"""
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_schedule(team_id: int, start: str, end: str, hydrate: str = "") -> dict:
    """從 MLB Stats API 抓取賽程"""
    url = (
        f"https://statsapi.mlb.com/api/v1/schedule"
        f"?teamId={team_id}&startDate={start}&endDate={end}&sportId=1"
    )
    if hydrate:
        url += f"&hydrate={hydrate}"
    return fetch_json(url)


def fetch_player_gamelog(player_id: int, season: int) -> list:
    """抓取球員整季出賽紀錄"""
    url = (
        f"https://statsapi.mlb.com/api/v1/people/{player_id}/stats"
        f"?stats=gameLog&season={season}&group=pitching"
    )
    data = fetch_json(url)
    stats = data.get("stats", [])
    if stats:
        return stats[0].get("splits", [])
    return []


def utc_to_tw(utc_str: str) -> str:
    """將 UTC 時間轉為台灣時間 (UTC+8)"""
    dt = datetime.strptime(utc_str, "%Y-%m-%dT%H:%M:%SZ")
    tw = dt + TW_OFFSET
    weekdays = ["一", "二", "三", "四", "五", "六", "日"]
    wd = weekdays[tw.weekday()]
    return tw.strftime(f"%m/%d ({wd}) %H:%M")


# ===== 鄧愷威專用 =====

def get_teng_week_games(start: str, end: str) -> list:
    """
    取得鄧愷威本週出賽/預定先發的比賽
    1. 已結束: 從 gameLog 找出本週有上場的比賽
    2. 未來: 從 schedule probablePitcher 找出預定先發
    """
    start_date = datetime.strptime(start, "%Y-%m-%d").date()
    end_date = datetime.strptime(end, "%Y-%m-%d").date()
    year = start_date.year

    # 收集本週 gamePk 對應的比賽資訊
    games = []
    seen_game_pks = set()

    # 1) 從 gameLog 找已完成的出賽紀錄
    try:
        splits = fetch_player_gamelog(TENG_PLAYER_ID, year)
        for sp in splits:
            game_date_str = sp.get("date", "")
            if not game_date_str:
                continue
            game_date = datetime.strptime(game_date_str, "%Y-%m-%d").date()
            if start_date <= game_date <= end_date:
                game_info = sp.get("game", {})
                game_pk = game_info.get("gamePk")
                stat = sp.get("stat", {})
                opponent = sp.get("opponent", {})
                is_home = sp.get("isHome", False)
                is_win = sp.get("isWin", False)

                ip = stat.get("inningsPitched", "?")
                er = stat.get("earnedRuns", "?")
                k = stat.get("strikeOuts", "?")
                bb = stat.get("baseOnBalls", "?")
                started = stat.get("gamesStarted", 0) > 0

                role = "先發" if started else "中繼"

                games.append({
                    "time": game_date_str,
                    "opponent": opponent.get("name", "TBD"),
                    "location": "主場" if is_home else "客場",
                    "venue": "",
                    "status": "✅ 勝" if is_win else "❌ 敗",
                    "score": "",
                    "role": role,
                    "pitching_line": f"{ip}IP {er}ER {k}K {bb}BB",
                    "is_future": False,
                    "game_pk": game_pk,
                })
                if game_pk:
                    seen_game_pks.add(game_pk)
    except Exception as e:
        print(f"  ⚠️ gameLog 抓取失敗: {e}")

    # 2) 從 schedule + probablePitcher 找未來先發
    try:
        data = fetch_schedule(ASTROS_TEAM_ID, start, end, hydrate="probablePitcher")
        for date_entry in data.get("dates", []):
            for game in date_entry.get("games", []):
                game_pk = game.get("gamePk")
                if game_pk in seen_game_pks:
                    continue  # 已從 gameLog 取得

                status_state = game["status"]["abstractGameState"]
                if status_state == "Final":
                    # 已結束但 gameLog 沒有 → 他沒上場
                    # 但也要檢查是否是 probablePitcher (可能剛打完 gameLog 還沒更新)
                    pass

                teams_data = game["teams"]
                is_home = teams_data["home"]["team"]["id"] == ASTROS_TEAM_ID
                our_side = "home" if is_home else "away"
                their_side = "away" if is_home else "home"

                probable = teams_data[our_side].get("probablePitcher", {})
                if probable.get("id") != TENG_PLAYER_ID:
                    # 也檢查已結束比賽是否有他的 probablePitcher 紀錄
                    if status_state == "Final":
                        if probable.get("id") == TENG_PLAYER_ID:
                            pass  # 會繼續執行下方邏輯
                        else:
                            continue
                    else:
                        continue

                opponent = teams_data[their_side]["team"]["name"]
                venue = game.get("venue", {}).get("name", "TBD")
                game_time = utc_to_tw(game["gameDate"])

                score = ""
                result = game["status"]["detailedState"]
                if status_state == "Final":
                    hs = teams_data["home"].get("score", "?")
                    aws = teams_data["away"].get("score", "?")
                    if is_home:
                        score = f" [{hs}:{aws}]"
                        won = teams_data["home"].get("isWinner", False)
                    else:
                        score = f" [{aws}:{hs}]"
                        won = teams_data["away"].get("isWinner", False)
                    result = "✅ 勝" if won else "❌ 敗"

                games.append({
                    "time": game_time,
                    "opponent": opponent,
                    "location": "主場" if is_home else "客場",
                    "venue": venue,
                    "status": result,
                    "score": score,
                    "role": "預定先發",
                    "pitching_line": "",
                    "is_future": status_state != "Final",
                    "game_pk": game_pk,
                })
    except Exception as e:
        print(f"  ⚠️ schedule 抓取失敗: {e}")

    # 按時間排序
    games.sort(key=lambda g: g["time"])
    return games


# ===== 老虎隊 (全賽程) =====

def get_tigers_week_games(start: str, end: str) -> list:
    """取得老虎隊本週全部賽程"""
    data = fetch_schedule(TIGERS_TEAM_ID, start, end)
    return format_team_schedule(data, TIGERS_TEAM_ID)


def format_team_schedule(data: dict, team_id: int) -> list:
    """解析 API 回傳資料"""
    games = []
    for date_entry in data.get("dates", []):
        for game in date_entry.get("games", []):
            teams_data = game["teams"]
            home = teams_data["home"]["team"]

            is_home = home["id"] == team_id
            opponent = teams_data["away" if is_home else "home"]["team"]["name"]
            location = "主場" if is_home else "客場"
            venue = game.get("venue", {}).get("name", "TBD")

            status = game["status"]["detailedState"]
            game_time = utc_to_tw(game["gameDate"])

            score = ""
            if status == "Final":
                hs = teams_data["home"].get("score", "?")
                aws = teams_data["away"].get("score", "?")
                if is_home:
                    score = f" [{hs}:{aws}]"
                    won = teams_data["home"].get("isWinner", False)
                else:
                    score = f" [{aws}:{hs}]"
                    won = teams_data["away"].get("isWinner", False)
                status = "✅ 勝" if won else "❌ 敗"

            games.append({
                "time": game_time,
                "opponent": opponent,
                "location": location,
                "venue": venue,
                "status": status,
                "score": score,
            })
    return games


def get_mlb_schedule():
    """主函式，回傳結構化資料供合併腳本使用"""
    start, end = get_week_range()
    all_games = {}

    # 鄧愷威 (只顯示他有出賽/預定先發的比賽)
    try:
        teng_games = get_teng_week_games(start, end)
        all_games[f"Houston Astros 太空人 - {TENG_NAME}"] = teng_games
    except Exception as e:
        all_games[f"Houston Astros 太空人 - {TENG_NAME}"] = []
        print(f"  ❌ 鄧愷威賽程抓取失敗: {e}")

    # 老虎隊 (全賽程)
    try:
        tigers_games = get_tigers_week_games(start, end)
        all_games["Detroit Tigers (老虎隊)"] = tigers_games
    except Exception as e:
        all_games["Detroit Tigers (老虎隊)"] = []
        print(f"  ❌ 老虎隊賽程抓取失敗: {e}")

    return start, end, all_games


def main():
    start, end = get_week_range()
    print(f"\n🏟️  MLB 本週賽程 ({start} ~ {end})")
    print(f"   所有時間為台灣時間 (UTC+8)")

    # === 鄧愷威 ===
    print(f"\n{'='*60}")
    print(f"⚾ Houston Astros 太空人 - {TENG_NAME}")
    print(f"   📅 {start} ~ {end}")
    print(f"   🔍 僅顯示鄧愷威出賽/預定先發場次")
    print(f"{'='*60}")

    try:
        teng_games = get_teng_week_games(start, end)
        if not teng_games:
            print("   本週無出賽/預定先發")
        else:
            for g in teng_games:
                role = f"[{g['role']}]"
                line = f"  {g['time']}  vs {g['opponent']}  ({g['location']}"
                if g['venue']:
                    line += f" @ {g['venue']}"
                line += f")  {role} {g['status']}{g['score']}"
                print(line)
                if g['pitching_line']:
                    print(f"    📊 投球: {g['pitching_line']}")
    except Exception as e:
        print(f"  ❌ 抓取失敗: {e}")

    # === 老虎隊 ===
    print(f"\n{'='*60}")
    print(f"⚾ Detroit Tigers (老虎隊)")
    print(f"   📅 {start} ~ {end}")
    print(f"{'='*60}")

    try:
        tigers_games = get_tigers_week_games(start, end)
        if not tigers_games:
            print("   本週無賽程")
        else:
            for g in tigers_games:
                print(
                    f"  {g['time']}  "
                    f"vs {g['opponent']}  "
                    f"({g['location']} @ {g['venue']})  "
                    f"{g['status']}{g['score']}"
                )
    except Exception as e:
        print(f"  ❌ 抓取失敗: {e}")

    print()


if __name__ == "__main__":
    main()
