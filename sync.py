"""서버가 모은 시세 중 내 PC에 없는 시간만 받는다."""
import gzip
import json
import re
import urllib.request

URL = "https://github.com/LETUED/pricetape/releases/download/data/"      # 비워 두면 받지 않는다
LIMIT = 5_000_000                         # 한 시간 자료는 0.1MB 안팎이다
KEY = re.compile(r"\d+(:\d+(\.\d+)*)?")


def get(name, url):
    with urllib.request.urlopen(url + name, timeout=30) as r:
        body = r.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError(f"{name}: 너무 큰 파일")
    return body


def check(body, ts):
    """애드온이 실행하는 파일에 들어갈 값이라, 번호와 숫자가 아닌 것은 거부한다"""
    data = json.loads(gzip.decompress(body))
    items = data["items"]
    if data["time"] != ts or not items:
        raise ValueError(f"{ts}: 시각이 다르거나 비어 있음")
    for key, s in items.items():
        if not KEY.fullmatch(key) or len(s) != 7 or not all(type(v) is int and v >= 0 for v in s):
            raise ValueError(f"{ts}: 형식이 잘못된 품목 {key[:40]!r}")
    return items


def pull(root, houses, now, url=None):
    import collect
    url = url or URL
    index, received, newest = json.loads(get("index.json", url)), 0, 0
    for house in houses:
        folder, times = root / house, index.get(house, [])
        have = set(collect.snapshots(folder))
        newest = max([newest, *times])
        for ts in times:
            if type(ts) is int and ts not in have and now - ts <= collect.KEEP_SECONDS:
                collect.save(folder, ts, check(get(f"{house}-{ts}.json.gz", url), ts))
                received += 1
    return {"received": received, "hours_behind": round((now - newest) / 3600, 1)}
