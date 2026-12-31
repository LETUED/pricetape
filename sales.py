"""내 PC에 쌓인 TSM 기록에서 하루 판매량 추정치 7일과 지난 30일 시세를 읽는다.

판매량은 지역 추정치이고 하루에 한 번 바뀐다. TSM 자료라 내 PC의 애드온에만 쓰고 서버에는 올리지 않는다.
"""
import sqlite3

import collect

DB = collect.ROOT / "data" / "market.db"
KST = 9 * 3600
DAYS = 7


def past(now, skip_hours, skip_items, path=DB):
    """(품목, 시, 통계 줄). 수집을 시작하기 전의 전 품목 시세.

    TSM도 같은 블리자드 자료를 받아 최저가가 완전히 같고, marketValueRecent는 98%가 실질 최저가와 10% 안쪽이다(12/27~31 비교).
    중앙값과 수량은 없어 0으로 둔다.
    """
    if not path.exists():
        return
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        at = now - collect.KEEP_SECONDS
        while row := db.execute("SELECT ah_time FROM obs WHERE ah_time>? ORDER BY ah_time LIMIT 1", (at,)).fetchone():
            at = row[0]
            hour = at // 3600
            if hour in skip_hours:
                continue
            for item, low, value, n in db.execute("SELECT id, minBuyout, marketValueRecent, numAuctions FROM obs WHERE ah_time=? AND minBuyout>0", (at,)):
                if item not in skip_items:
                    yield str(item), hour, [low, max(low, value or 0), 0, 0, 0, 0, n or 0]
    finally:
        db.close()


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
