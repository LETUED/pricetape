"""지난 30일을 Forever AH(https://forever-ah.com/api/)에서 품목마다 한 번씩 받아 내 PC 차트에만 쓴다.

출처: Forever AH, Blizzard Battle.net API. 다시 배포하지 않는다. 한 번에 하나씩, 초당 1회 이하로 요청한다.
전 품목에 하루쯤 걸려서 collect.py가 실행될 때마다 조금씩 이어받고, 다 받으면 더 요청하지 않는다.
"""
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from calendar import timegm
from contextlib import closing

import collect

DB = collect.DATA / "past.db"
WATCH = collect.ROOT / "watchlist.txt"
URL = "https://forever-ah.com/v1/houses/34/items/{}/history?resolution=hour&from={}"    # 34 = kr/110
TRIES = 5
WAIT = 1.1


def watch_ids():
    if not WATCH.exists():
        return []
    return [int(m[1]) for m in re.finditer(r"^\s*(\d+)", WATCH.read_text(encoding="utf-8-sig"), re.M)]


def open_db(path=None):
    db = sqlite3.connect(path or DB, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS past (item INTEGER, hour INTEGER, low INTEGER, p10 INTEGER, p50 INTEGER,"
               " qty INTEGER, n INTEGER, PRIMARY KEY (item, hour)) WITHOUT ROWID")
    db.execute("CREATE TABLE IF NOT EXISTS todo (item INTEGER PRIMARY KEY, rank INTEGER, tries INTEGER DEFAULT 0, done INTEGER DEFAULT 0)")
    return db


def convert(points):
    """(시, 최저, 10%, 중앙, 수량, 건수). 90%와 최고가는 제공되지 않는다"""
    return [(timegm(time.strptime(p["ts"][:19], "%Y-%m-%dT%H:%M:%S")) // 3600,
             p["min_unit"], p["p10_unit"], p["median_unit"], p["quantity"], p["listings"]) for p in points if p.get("p10_unit")]


def store(db, item, rows):
    with db:
        db.executemany("INSERT OR REPLACE INTO past VALUES (?,?,?,?,?,?,?)", [(item, *r) for r in rows])


def rows(now, skip=(), path=None):
    """(품목, 시, 통계 줄). skip은 직접 모은 시각"""
    path = path or DB
    if not path.exists():
        return
    with closing(open_db(path)) as db:
        with db:
            db.execute("DELETE FROM past WHERE hour < ?", ((now - collect.KEEP_SECONDS) // 3600,))
        for item, hour, low, p10, p50, qty, n in db.execute("SELECT * FROM past"):
            if hour not in skip:
                yield str(item), hour, [low, p10, p50, 0, 0, qty, n]


def plan(db, snaps, sold):
    """받을 순서: 관심 품목, 하루 거래액이 큰 품목, 나머지는 매물 금액순"""
    worth = {}
    for items in snaps:
        for key, s in items.items():
            item = key.split(":")[0]
            days = sold.get(item, {}).values()
            traded = sum(days) / len(days) * s[1] if days else 0
            worth[int(item)] = max(worth.get(int(item), (0, 0)), (traded, s[1] * s[5]))
    watch = [i for i in watch_ids() if i in worth]
    order = dict.fromkeys(watch + sorted(worth, key=worth.get, reverse=True))
    with db:
        db.executemany("INSERT OR IGNORE INTO todo (item, rank) VALUES (?,?)", [(i, n) for n, i in enumerate(order)])


def download(item, now):
    start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - collect.KEEP_SECONDS))
    with urllib.request.urlopen(URL.format(item, start), timeout=60) as r:
        body = json.load(r)
    if body.get("resolution") != "hour":
        raise ValueError(f"시간별 자료가 아님: {body.get('resolution')}")
    return convert(body["points"] or [])


def run(seconds, snaps=None, sold=None, path=None, download=download, sleep=time.sleep, clock=time.time):
    """정해진 시간만큼 받고 진행 상황을 돌려준다"""
    end, bad = clock() + seconds, 0
    with closing(open_db(path)) as db:
        if not db.execute("SELECT 1 FROM todo LIMIT 1").fetchone():
            plan(db, snaps() if snaps else [], sold() if sold else {})
        while clock() < end:
            row = db.execute("SELECT item FROM todo WHERE done=0 AND tries<? ORDER BY tries, rank LIMIT 1", (TRIES,)).fetchone()
            if not row:
                break
            try:
                store(db, row[0], download(row[0], clock()))
                ok, pause, bad = True, WAIT, 0
            except urllib.error.HTTPError as e:
                ok = e.code == 404            # 그 사이트에 기록이 없는 품목
                again = e.headers.get("Retry-After") if e.headers else None
                bad += not ok
                pause = WAIT if ok else max(int(again) if again and again.isdigit() else 0, 5 * 2 ** min(bad, 5))
                if e.code in (429, 503):      # 사이트가 바쁜 것이지 품목 잘못이 아니므로 횟수에 넣지 않는다
                    if clock() + pause >= end:
                        break
                    sleep(pause)
                    continue
            except (OSError, ValueError, KeyError, TypeError):
                ok, bad = False, bad + 1
                pause = 5 * 2 ** min(bad, 5)
            with db:
                db.execute("UPDATE todo SET done=?, tries=tries+1 WHERE item=?", (ok, row[0]))
            if clock() + pause >= end:
                break
            sleep(pause)
        done, total, failed = db.execute("SELECT sum(done), count(*), sum(done=0 AND tries>=?) FROM todo", (TRIES,)).fetchone()
        return {"done": done or 0, "total": total, "failed": failed or 0}


def finished():
    if not DB.exists():
        return False
    with closing(open_db()) as db:
        left, total = db.execute("SELECT sum(done=0 AND tries<?), count(*) FROM todo", (TRIES,)).fetchone()
        return total > 0 and not left


def step(seconds):
    import export_addon
    import sales
    folder = collect.DATA / export_addon.HOUSE
    return run(seconds, lambda: [export_addon.reader(folder / f"{t}.json.gz")() for t in collect.snapshots(folder)[-48:]],
               lambda: sales.load(int(time.time())))


if __name__ == "__main__":
    print(step(60))
