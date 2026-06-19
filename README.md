# Sports Schedule Fetcher 🏐⚾🎮

每週運動賽程自動抓取工具，所有時間顯示為**台灣時間 (UTC+8)**。

## 涵蓋賽事

| 賽事 | 資料來源 | 說明 |
|------|----------|------|
| VNL 排球國家聯賽 | Volleyball World API | 男排 & 女排 |
| MLB 美國職棒 | MLB Stats API | 鄧愷威 (太空人) + 老虎隊 |
| LOL MSI | LoL Esports API | 2026 MSI (6/28 - 7/12) |

## 使用方式

```bash
# 個別執行
python fetch_vnl.py
python fetch_mlb.py
python fetch_lol_msi.py

# 一次看全部
python fetch_all_sports.py
```

## 需求

- Python 3.10+
- 無需安裝額外套件 (僅使用 stdlib)

## API 說明

- **Volleyball World**: `https://en.volleyballworld.com/api/v1/globalschedule/{from}/{to}`
- **MLB Stats API**: `https://statsapi.mlb.com/api/v1/` (免費, 無需認證)
- **LoL Esports API**: `https://esports-api.lolesports.com/persisted/gw/` (需 x-api-key header)
