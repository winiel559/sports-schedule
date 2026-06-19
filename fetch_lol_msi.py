"""
LOL MSI (Mid-Season Invitational) 2026 每週賽程抓取
資料來源:
  主要: LoL Esports 官方 API (需 x-api-key)
  備用: Liquipedia API
使用方式: python fetch_lol_msi.py

注意: MSI 2026 日期為 2026/06/28 ~ 2026/07/12
      地點: 韓國大田 (Daejeon Convention Center II)
"""
import io
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta
from html.parser import HTMLParser

# Windows 終端 UTF-8 輸出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TW_OFFSET = timedelta(hours=8)

# LoL Esports 官方 API (公開已知 key)
LOL_API_KEY = "0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z"
LOL_API_BASE = "https://esports-api.lolesports.com/persisted/gw"
MSI_LEAGUE_ID = "98767991295297326"

MSI_INFO = {
    "name": "2026 Mid-Season Invitational (MSI)",
    "location": "韓國大田 Daejeon Convention Center Ⅱ",
    "start": "2026-06-28",
    "end": "2026-07-12",
    "stages": {
        "Play-In": "06/28 ~ 07/01",
        "Bracket Stage": "07/03 ~ 07/12",
    },
    "teams": {
        "Bracket Stage": [
            ("BLG", "Bilibili Gaming", "LPL #1"),
            ("TES", "Top Esports", "LPL #2"),
            ("HLE", "Hanwha Life Esports", "LCK #1"),
            ("LYON", "LYON", "LCS #1"),
            ("FUR", "FURIA", "CBLOL #1"),
            ("G2", "G2 Esports", "LEC #1"),
            ("TSW", "Secret Whales", "LCP #1"),
        ],
        "Play-In": [
            ("T1", "T1", "LCK #2"),
            ("TL", "Team Liquid", "LCS #2"),
            ("KC", "Karmine Corp", "LEC #2"),
            ("DCG", "Deep Cross Gaming", "LCP #2"),
        ],
    },
}


# ===== LoL Esports 官方 API =====

def fetch_lol_esports_schedule() -> list:
    """從 LoL Esports 官方 API 抓取 MSI 賽程"""
    url = f"{LOL_API_BASE}/getSchedule?hl=zh-TW&leagueId={MSI_LEAGUE_ID}"
    req = urllib.request.Request(
        url,
        headers={
            "x-api-key": LOL_API_KEY,
            "User-Agent": "Mozilla/5.0",
        }
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    events = data.get("data", {}).get("schedule", {}).get("events", [])
    matches = []
    for ev in events:
        start_time = ev.get("startTime", "")
        state = ev.get("state", "")
        block = ev.get("blockName", "")
        match_info = ev.get("match", {})
        teams = match_info.get("teams", [])

        team_left = teams[0].get("code", "TBD") if len(teams) > 0 else "TBD"
        team_right = teams[1].get("code", "TBD") if len(teams) > 1 else "TBD"

        score = "vs"
        if state == "completed":
            r1 = teams[0].get("result", {}) if len(teams) > 0 else {}
            r2 = teams[1].get("result", {}) if len(teams) > 1 else {}
            if r1 and r2:
                score = f"{r1.get('gameWins', 0)}:{r2.get('gameWins', 0)}"

        # Parse time
        try:
            if start_time.endswith("Z"):
                dt = datetime.strptime(start_time, "%Y-%m-%dT%H:%M:%SZ")
            else:
                dt = datetime.strptime(start_time[:19], "%Y-%m-%dT%H:%M:%S")
            timestamp = int(dt.timestamp()) if dt.year > 1970 else 0
        except (ValueError, OSError):
            timestamp = 0

        matches.append({
            "timestamp": timestamp,
            "team_left": team_left,
            "team_right": team_right,
            "stage": block,
            "round": block,
            "score": score,
        })
    return matches


class MatchScheduleParser(HTMLParser):
    """解析 Liquipedia HTML 中的比賽資料"""

    def __init__(self):
        super().__init__()
        self.matches = []
        self.in_match_row = False
        self.in_date = False
        self.in_round = False
        self.in_team_left = False
        self.in_team_right = False
        self.in_score = False
        self.current_match = {}
        self.capture_text = False
        self.text_buffer = ""
        self.current_stage = ""
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        cls = attr_dict.get("class", "")

        if tag == "h2":
            self.in_heading = True
            self.text_buffer = ""

        if tag == "tr" and "Match" in cls:
            self.in_match_row = True
            self.current_match = {"stage": self.current_stage}

        if self.in_match_row:
            if tag == "td" and "Date" in cls:
                self.in_date = True
            elif tag == "td" and "Round" in cls:
                self.in_round = True
                self.capture_text = True
                self.text_buffer = ""
            elif tag == "td" and "TeamLeft" in cls:
                self.in_team_left = True
                self.capture_text = True
                self.text_buffer = ""
            elif tag == "td" and "TeamRight" in cls:
                self.in_team_right = True
                self.capture_text = True
                self.text_buffer = ""
            elif tag == "td" and "Score" in cls:
                self.in_score = True
                self.capture_text = True
                self.text_buffer = ""

        if self.in_date and tag == "span":
            ts = attr_dict.get("data-timestamp")
            if ts:
                self.current_match["timestamp"] = int(ts)

    def handle_endtag(self, tag):
        if tag == "h2" and self.in_heading:
            self.in_heading = False
            text = self.text_buffer.strip()
            if "Play-In" in text:
                self.current_stage = "Play-In"
            elif "Bracket" in text:
                self.current_stage = "Bracket Stage"

        if tag == "tr" and self.in_match_row:
            self.in_match_row = False
            if "timestamp" in self.current_match:
                self.matches.append(self.current_match)

        if tag == "td":
            if self.in_round:
                self.current_match["round"] = self.text_buffer.strip()
                self.in_round = False
                self.capture_text = False
            elif self.in_team_left:
                text = self.text_buffer.strip()
                self.current_match["team_left"] = text if text else "TBD"
                self.in_team_left = False
                self.capture_text = False
            elif self.in_team_right:
                text = self.text_buffer.strip()
                self.current_match["team_right"] = text if text else "TBD"
                self.in_team_right = False
                self.capture_text = False
            elif self.in_score:
                text = self.text_buffer.strip()
                score_match = re.search(r'(\d+)\s*[-:]\s*(\d+)', text)
                if score_match:
                    self.current_match["score"] = f"{score_match.group(1)}:{score_match.group(2)}"
                else:
                    self.current_match["score"] = "vs"
                self.in_score = False
                self.capture_text = False
            self.in_date = False

    def handle_data(self, data):
        if self.in_heading:
            self.text_buffer += data
        if self.capture_text:
            self.text_buffer += data


def fetch_msi_schedule_html() -> str:
    """從 Liquipedia API 抓取 MSI 賽程 HTML"""
    url = (
        "https://liquipedia.net/leagueoflegends/api.php"
        "?action=parse"
        "&page=Mid-Season_Invitational/2026/Match_Schedule"
        "&format=json&prop=text"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SportsScheduleBot/1.0 (personal use)"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["parse"]["text"]["*"]


def timestamp_to_tw(ts: int) -> str:
    """Unix timestamp 轉台灣時間"""
    dt = datetime.utcfromtimestamp(ts)
    tw = dt + TW_OFFSET
    weekdays = ["一", "二", "三", "四", "五", "六", "日"]
    wd = weekdays[tw.weekday()]
    return tw.strftime(f"%m/%d ({wd}) %H:%M")


def get_week_range():
    """取得本週一到週日"""
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def filter_week_matches(matches: list, monday: datetime, sunday: datetime) -> list:
    """篩選本週比賽"""
    result = []
    mon_ts = int(monday.replace(hour=0, minute=0, second=0).timestamp()) - 8 * 3600
    sun_ts = int(sunday.replace(hour=23, minute=59, second=59).timestamp()) - 8 * 3600

    for m in matches:
        ts = m.get("timestamp", 0)
        if mon_ts <= ts <= sun_ts:
            m["time_tw"] = timestamp_to_tw(ts)
            result.append(m)
    return result


def get_lol_msi_schedule():
    """主函式，回傳結構化資料供合併腳本使用"""
    monday, sunday = get_week_range()

    matches = []

    # 嘗試官方 API
    try:
        print("  📡 嘗試 LoL Esports 官方 API...")
        matches = fetch_lol_esports_schedule()
        if matches:
            print("  ✅ 官方 API 成功")
    except Exception as e:
        print(f"  ⚠️ 官方 API 失敗 ({e})，嘗試 Liquipedia...")

    # 備用: Liquipedia
    if not matches:
        try:
            print("  📡 嘗試 Liquipedia API...")
            html = fetch_msi_schedule_html()
            parser = MatchScheduleParser()
            parser.feed(html)
            matches = parser.matches
            if matches:
                print("  ✅ Liquipedia API 成功")
        except Exception as e:
            print(f"  ⚠️ Liquipedia 抓取失敗: {e}")

    week_matches = filter_week_matches(matches, monday, sunday) if matches else []

    games = []
    for m in week_matches:
        games.append({
            "time": m.get("time_tw", "TBD"),
            "team_left": m.get("team_left", "TBD"),
            "team_right": m.get("team_right", "TBD"),
            "stage": m.get("stage", ""),
            "round": m.get("round", ""),
            "score": m.get("score", "vs"),
        })

    return (
        monday.strftime("%Y-%m-%d"),
        sunday.strftime("%Y-%m-%d"),
        {"MSI 2026": games},
    )


def main():
    monday, sunday = get_week_range()
    print(f"\n🎮 LOL MSI 2026 賽程")
    print(f"   📅 查詢範圍: {monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')}")
    print(f"   📍 {MSI_INFO['location']}")
    print(f"   🏆 賽事日期: {MSI_INFO['start']} ~ {MSI_INFO['end']}")
    print(f"   所有時間為台灣時間 (UTC+8)")

    # 顯示參賽隊伍
    print(f"\n{'='*60}")
    print("📋 參賽隊伍")
    print(f"{'='*60}")
    for stage, teams in MSI_INFO["teams"].items():
        print(f"\n  【{stage}】")
        for abbr, name, region in teams:
            print(f"    {abbr:5s} {name:25s} ({region})")

    # 顯示賽程階段
    print(f"\n{'='*60}")
    print("📅 賽程階段")
    print(f"{'='*60}")
    for stage, dates in MSI_INFO["stages"].items():
        print(f"  {stage}: {dates}")

    # 抓取本週比賽
    print(f"\n{'='*60}")
    print(f"🎯 本週比賽 ({monday.strftime('%Y-%m-%d')} ~ {sunday.strftime('%Y-%m-%d')})")
    print(f"{'='*60}")

    all_matches = []

    # 嘗試官方 API
    try:
        print("  📡 嘗試 LoL Esports 官方 API...")
        all_matches = fetch_lol_esports_schedule()
        if all_matches:
            print("  ✅ 官方 API 成功")
    except Exception as e:
        print(f"  ⚠️ 官方 API 失敗 ({e})")

    # 備用: Liquipedia
    if not all_matches:
        try:
            print("  📡 嘗試 Liquipedia API...")
            html = fetch_msi_schedule_html()
            parser = MatchScheduleParser()
            parser.feed(html)
            all_matches = parser.matches
            if all_matches:
                print("  ✅ Liquipedia API 成功")
        except Exception as e:
            print(f"  ❌ 抓取失敗: {e}")

    if all_matches:
        week_matches = filter_week_matches(all_matches, monday, sunday)

        if not week_matches:
            today = datetime.now()
            msi_start = datetime.strptime(MSI_INFO["start"], "%Y-%m-%d")
            if today < msi_start:
                days_left = (msi_start - today).days
                print(f"  本週無比賽 (MSI 尚未開始，倒數 {days_left} 天)")
            else:
                print("  本週無比賽")
        else:
            for m in week_matches:
                time_tw = m.get("time_tw", "TBD")
                tl = m.get("team_left", "TBD")
                tr = m.get("team_right", "TBD")
                stage = m.get("stage", "")
                rnd = m.get("round", "")
                score = m.get("score", "vs")
                print(f"  {time_tw}  {tl} {score} {tr}  ({stage} - {rnd})")

        # 顯示完整賽程總覽
        if all_matches:
            print(f"\n{'='*60}")
            print("📅 完整賽程總覽")
            print(f"{'='*60}")
            current_stage = ""
            for m in sorted(all_matches, key=lambda x: x.get("timestamp", 0)):
                stage = m.get("stage", "")
                if stage != current_stage:
                    current_stage = stage
                    print(f"\n  【{stage}】")
                time_tw = timestamp_to_tw(m["timestamp"])
                tl = m.get("team_left", "TBD")
                tr = m.get("team_right", "TBD")
                rnd = m.get("round", "")
                score = m.get("score", "vs")
                print(f"    {time_tw}  {tl} {score} {tr}  ({rnd})")
    else:
        today = datetime.now()
        msi_start = datetime.strptime(MSI_INFO["start"], "%Y-%m-%d")
        if today < msi_start:
            days_left = (msi_start - today).days
            print(f"  ❌ 無法抓取賽程資料 (MSI 倒數 {days_left} 天)")
        else:
            print("  ❌ 無法抓取賽程資料")

    print()


if __name__ == "__main__":
    main()
