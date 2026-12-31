"""관심 품목의 지난 30일을 Forever AH(https://forever-ah.com/api/)에서 한 번 받아 내 PC 차트에만 쓴다.

출처: Forever AH, Blizzard Battle.net API. 다시 배포하지 않는다. 초당 1회 이하로 요청하고, 받은 품목은 건너뛴다.
"""
import json
import re
import time
import urllib.request
from calendar import timegm

import collect

FOLDER = collect.DATA / "backfill"
WATCH = collect.ROOT / "watchlist.txt"
URL = "https://forever-ah.com/v1/houses/34/items/{}/history?resolution=hour&from={}"    # 34 = kr/110


def watch_ids():
    return [int(m[1]) for m in re.finditer(r"^\s*(\d+)", WATCH.read_text(encoding="utf-8-sig"), re.M)]


def convert(points):
    """시각 -> 통계 줄. 90%와 최고가는 제공되지 않아 0"""
    return {timegm(time.strptime(p["ts"][:19], "%Y-%m-%dT%H:%M:%S")):
            [p["min_unit"], p["p10_unit"], p["median_unit"], 0, 0, p["quantity"], p["listings"]]
            for p in points if p.get("p10_unit")}


def load(now):
    out = {}
    for path in FOLDER.glob("*.json"):
        rows = {int(t): v for t, v in json.loads(path.read_text(encoding="utf-8")).items()}
        keep = {t: v for t, v in rows.items() if now - t <= collect.KEEP_SECONDS}
        if len(keep) < len(rows):
            collect.write_atomic(path, json.dumps(keep).encode())
        out[path.stem] = keep
    return out


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - collect.KEEP_SECONDS))
    done, failed = 0, []
    for item in watch_ids():
        path = FOLDER / f"{item}.json"
        if path.exists():
            continue
        try:
            with urllib.request.urlopen(URL.format(item, start), timeout=15) as r:
                body = json.load(r)
            if body.get("resolution") != "hour":
                raise ValueError(f"시간별 자료가 아님: {body.get('resolution')}")
            collect.write_atomic(path, json.dumps(convert(body["points"])).encode())
            done += 1
        except Exception as e:
            failed.append(f"{item}: {type(e).__name__} {e}"[:90])
        time.sleep(1.1)
    print(f"받음 {done}, 실패 {len(failed)}", *failed[:5], sep="\n")


if __name__ == "__main__":
    main()
