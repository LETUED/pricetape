"""TSM이 추정한 하루 판매량의 최근 7일치를 읽는다.

지역 추정치이고 하루에 한 번 바뀐다. TSM 자료라 내 PC의 애드온에만 쓰고 서버에는 올리지 않는다.
"""
import sqlite3

import collect

DB = collect.ROOT / "data" / "market.db"
KST = 9 * 3600
DAYS = 7


def load(now, path=DB):
    """품목 -> {날짜(현지 epoch 일수): 하루 판매량 x 100}. 0은 팔린 기록이 없는 날"""
    if not path.exists():
        return {}
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        first = (now + KST) // 86400 - DAYS + 1
        at, last = now - (DAYS + 1) * 86400, {}
        while row := db.execute("SELECT ah_time, region_time FROM obs WHERE ah_time>? ORDER BY ah_time LIMIT 1", (at,)).fetchone():
            at = row[0]
            last[(row[1] + KST) // 86400] = at      # 같은 날 여러 번 기록돼도 값은 같다
        out = {}
        for day, at in last.items():
            if day >= first:
                for item, sold in db.execute("SELECT id, soldPerDay FROM obs WHERE ah_time=? AND soldPerDay IS NOT NULL", (at,)):
                    out.setdefault(str(item), {})[day] = round(sold / 10)
        return out
    finally:
        db.close()
