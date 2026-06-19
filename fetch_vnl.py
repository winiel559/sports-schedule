"""
VNL 排球國家聯賽每週賽程抓取 - 男排 & 女排
資料來源: Volleyball World 官方 API (en.volleyballworld.com)

使用方式: python fetch_vnl.py
"""
import io
import json
import sys
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import unquote

# Windows 終端 UTF-8 輸出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TW_OFFSET = timedelta(hours=8)


def get_week_range():
    """取得本週一到週日的日期範圍"""
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def utc_to_tw(timestamp_str: str) -> str:
    """將 UTC 時間轉為台灣時間 (格式: MM/DD (星期) HH:MM)"""
    ts = timestamp_str.rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f"):
        try:
            dt = datetime.strptime(ts, fmt)
            break
        except ValueError:
            continue
    else:
        return timestamp_str

    tw = dt + TW_OFFSET
    weekdays = ["一", "二", "三", "四", "五", "六", "日"]
    return tw.strftime(f"%m/%d ({weekdays[tw.weekday()]}) %H:%M")


def utc_to_tw_date(timestamp_str: str) -> datetime:
    """將 UTC 時間轉為台灣時間的 datetime"""
    ts = timestamp_str.rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f"):
        try:
            return datetime.strptime(ts, fmt) + TW_OFFSET
        except ValueError:
            continue
    return None


def _fetch_json(url: str, timeout: int = 30) -> dict:
    """通用 JSON 抓取"""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_teams_from_url(url: str) -> list:
    """從 matchCenterUrl 提取隊伍名稱"""
    if "match=" not in url:
        return []
    try:
        match_part = url.split("match=")[1]
        match_part = unquote(match_part).replace("+", " ")
        parts = match_part.split("-vs-")
        if len(parts) == 2:
            return [parts[0].strip(), parts[1].strip()]
    except (IndexError, ValueError):
        pass
    return []


def fetch_vnl_matches(start_date: str, end_date: str, monday: datetime, sunday: datetime) -> dict:
    """從 Volleyball World API 抓取 VNL 室內排球賽程，過濾台灣時間本週範圍"""
    mon_date = monday.date()
    sun_date = sunday.date()
    men_games = []
    women_games = []

    data = _fetch_json(
        f"https://en.volleyballworld.com/api/v1/globalschedule/{start_date}/{end_date}"
    )
    matches = data.get("matches", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

    for match in matches:
        slug = match.get("competitionSlug", "")
        discipline = match.get("discipline", "")
        if "vnl" not in slug.lower() or discipline != "volley":
            continue

        gender = match.get("gender", "")
        utc_str = match.get("matchDateUtc", "")
        if not utc_str:
            continue

        # 台灣時間範圍過濾
        tw_dt = utc_to_tw_date(utc_str)
        if tw_dt and not (mon_date <= tw_dt.date() <= sun_date):
            continue

        # 從 matchCenterUrl 取得隊名
        url = match.get("matchCenterUrl", "")
        teams = _extract_teams_from_url(url)
        home = teams[0] if teams else f"Team {match.get('teamANo', '?')}"
        away = teams[1] if teams else f"Team {match.get('teamBNo', '?')}"

        city = match.get("city", "")
        country_code = match.get("countryCode", "")
        location = f"{city}, {country_code}" if city else country_code

        match_status = match.get("matchStatus", 0)
        round_name = match.get("roundName", "")
        pool = match.get("pool", {})
        pool_name = pool.get("name", "") if pool else ""

        score_a = match.get("teamAScore", -2147483648)
        score_b = match.get("teamBScore", -2147483648)

        score = ""
        status = "預定"
        if match_status == 2:
            if score_a >= 0 and score_b >= 0:
                score = f" [{score_a}:{score_b}]"
            status = "已結束"
        elif match_status == 1:
            status = "🔴 進行中"
        elif match_status == 0:
            status = "未開始"

        game = {
            "time": utc_to_tw(utc_str.replace("Z", "")),
            "time_sort": utc_str.replace("Z", ""),
            "home": home,
            "away": away,
            "location": location,
            "status": status,
            "score": score,
            "round": round_name or pool_name or "?",
        }

        if gender == "Men":
            men_games.append(game)
        else:
            women_games.append(game)

    # 依時間排序
    men_games.sort(key=lambda x: x.get("time_sort", ""))
    women_games.sort(key=lambda x: x.get("time_sort", ""))

    return {"Men": men_games, "Women": women_games}


# ===== 主函式 =====

GENDER_LABELS = {
    "Men": {"name": "VNL 男排", "full": "FIVB Volleyball Men's Nations League"},
    "Women": {"name": "VNL 女排", "full": "FIVB Volleyball Women's Nations League"},
}


def get_vnl_schedule():
    """主函式，回傳結構化資料供合併腳本使用"""
    monday, sunday = get_week_range()
    start_str = monday.strftime("%Y-%m-%d")
    end_str = sunday.strftime("%Y-%m-%d")
    # 多查 1 天處理 UTC/+8 邊界
    vw_end = (sunday + timedelta(days=1)).strftime("%Y-%m-%d")

    print(f"  📡 抓取 VNL 賽程 (Volleyball World API)...")
    vw_data = fetch_vnl_matches(start_str, vw_end, monday, sunday)

    result = {}
    for gender, info in GENDER_LABELS.items():
        label = f"{info['name']} ({info['full']})"
        games = vw_data.get(gender, [])
        print(f"     {info['name']}: {len(games)} 場")
        result[label] = games

    return start_str, end_str, result


def main():
    monday, sunday = get_week_range()
    print(f"\n🏐 VNL 本週賽程 ({monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')})")
    print(f"   所有時間為台灣時間 (UTC+8)")

    start_str, end_str, all_games = get_vnl_schedule()

    total = 0
    for league_name, games in all_games.items():
        print(f"\n{'='*60}")
        print(f"🏐 {league_name}")
        print(f"   📅 {start_str} ~ {end_str}")
        print(f"{'='*60}")

        if not games:
            print("   本週無賽程")
            continue

        for g in games:
            print(
                f"  {g['time']}  "
                f"{g['home']} vs {g['away']}{g['score']}  "
                f"({g['round']} @ {g['location']})  "
                f"{g['status']}"
            )
        total += len(games)

    print(f"\n📊 本週 VNL 共 {total} 場比賽")
    print()


if __name__ == "__main__":
    main()
