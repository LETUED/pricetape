"""지난 30일을 Forever AH(https://forever-ah.com/api/)에서 품목마다 한 번씩 받아 내 PC 차트에만 쓴다.

출처: Forever AH, Blizzard Battle.net API. 다시 배포하지 않는다. 초당 1회 이하로 요청한다.
전 품목에 몇 시간 걸려서 collect.py가 실행될 때마다 조금씩 이어받고, 다 받으면 더 요청하지 않는다.
"""
import gzip
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from calendar import timegm
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import closing

import collect

DB = collect.DATA / "past.db"
WATCH = collect.ROOT / "watchlist.txt"
URL = "https://forever-ah.com/v1/houses/34/items/{}/history?resolution=hour&from={}"    # 34 = kr/110
TRIES = 5
WAIT = 1.1                                # 요청을 시작하는 간격(초)
FIRST, MOST = 2, 4                        # 겹쳐 받는 개수의 처음과 최대. 8개로는 다섯에 하나가 503이었다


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


def received(path=None):
    """Forever AH에서 이미 받은 품목"""
    path = path or DB
    if not path.exists():
        return set()
    with closing(open_db(path)) as db:
        return {i for i, in db.execute("SELECT item FROM todo WHERE done=1 AND EXISTS (SELECT 1 FROM past WHERE past.item=todo.item)")}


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
    req = urllib.request.Request(URL.format(item, start), headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        body = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
    if body.get("resolution") != "hour":
        raise ValueError(f"시간별 자료가 아님: {body.get('resolution')}")
    return convert(body["points"] or [])


def fault(e):
    """(사이트가 바쁜가, 기록이 없는 품목인가, 기다리라는 초)"""
    code = getattr(e, "code", None)
    again = e.headers.get("Retry-After") if code and e.headers else None
    return code in (429, 503), code == 404, int(again) if again and again.isdigit() else 0


def run(seconds, snaps=None, sold=None, path=None, download=download, sleep=time.sleep, clock=time.time, pool=None):
    """정해진 시간만큼 받고 진행 상황을 돌려준다.

    응답이 9초쯤 걸려서 여러 개를 겹쳐 받는다. 시작 간격은 그 사이트의 안내(초당 1회)를 지키고, 바쁘다고 하면 반으로 줄인다.
    """
    end, start_at, width, bad, busy = clock() + seconds, 0, FIRST, 0, 0
    waiting, own = {}, pool or ThreadPoolExecutor(MOST)
    with closing(open_db(path)) as db, own:
        if not db.execute("SELECT 1 FROM todo LIMIT 1").fetchone():
            plan(db, snaps() if snaps else [], sold() if sold else {})
        while True:
            asked = set(waiting.values())
            left = [i for i, in db.execute("SELECT item FROM todo WHERE done=0 AND tries<? ORDER BY tries, rank LIMIT ?",
                                           (TRIES, len(asked) + 1)) if i not in asked]
            now = clock()
            can = left and max(now, start_at) < end and len(waiting) < width
            if can and now >= start_at:
                waiting[own.submit(download, left[0], now)] = left[0]
                start_at = now + WAIT
                continue
            if not waiting:
                if not can:
                    break
                sleep(start_at - now)
                continue
            for future in wait(waiting, start_at - now if can else None, FIRST_COMPLETED)[0]:
                item, e = waiting.pop(future), future.exception()
                if e and not isinstance(e, (OSError, ValueError, KeyError, TypeError)):
                    raise e
                crowded, absent, again = fault(e) if e else (False, False, 0)
                if e and not absent:
                    bad, width = bad + 1, max(1, width // 2)
                    start_at = max(start_at, clock() + max(again, 5 * 2 ** min(bad, 5)))
                else:
                    bad, width = 0, min(MOST, width + 1)
                if crowded:                   # 품목 잘못이 아니므로 횟수에 넣지 않는다
                    busy += 1
                    continue
                if not e:
                    store(db, item, future.result())
                with db:
                    db.execute("UPDATE todo SET done=?, tries=tries+1 WHERE item=?", (not e or absent, item))
        done, total, failed = db.execute("SELECT sum(done), count(*), sum(done=0 AND tries>=?) FROM todo", (TRIES,)).fetchone()
        return {"done": done or 0, "total": total, "failed": failed or 0, "busy": busy}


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
