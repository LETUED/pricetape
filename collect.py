"""블리자드 API에서 경매장 전체 매물을 받아 품목별 통계만 저장한다.

10분마다 실행되지만 자료가 바뀌지 않았으면(304) 아무것도 저장하지 않는다.
매물 원본은 저장하지 않는다. 약관에 따라 30일이 지난 자료는 지운다.
"""
import base64
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "bnet.env"
DATA = ROOT / "data" / "pricetape"
STATUS = DATA / "status.json"
HOUSES = [("kr", 2, 110)]                 # 지역, 룰셋, 경매장
PAST_SECONDS = 480
KEEP_SECONDS = 30 * 86400 - 6 * 3600      # 약관 한도 30일. PC가 잠깐 꺼져 있어도 넘지 않게 6시간 일찍 지운다


class NotReady(Exception):
    """두 목록의 갱신 시각이 달라 다음 실행에서 다시 받아야 함"""


def item_key(item):
    # context와 modifier 28은 같은 물건에도 제각각 붙는다. 랜덤 옵션은 bonus_lists로만 구분된다
    bonus = item.get("bonus_lists")
    return f"{item['id']}:{'.'.join(map(str, sorted(bonus)))}" if bonus else str(item["id"])


def summarize(listings):
    """품목 -> [최저, 10%, 중앙, 90%, 최고, 수량, 건수]. 백분위는 수량 가중"""
    groups = defaultdict(list)
    for x in listings:
        price = x.get("unit_price") or x.get("buyout", 0) // x["quantity"]
        if price > 0:
            groups[item_key(x["item"])].append((price, x["quantity"]))
    out = {}
    for key, rows in groups.items():
        rows.sort()
        total = sum(q for _, q in rows)
        marks, seen = [], 0
        for price, qty in rows:
            seen += qty
            while len(marks) < 3 and seen * 10 >= (1, 5, 9)[len(marks)] * total:
                marks.append(price)
        out[key] = [rows[0][0], *marks, rows[-1][0], total, len(rows)]
    return out


def write_atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def save(folder, ts, items):
    folder.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"time": ts, "items": items}, separators=(",", ":")).encode()
    write_atomic(folder / f"{ts}.json.gz", gzip.compress(body))


def snapshots(folder):
    return sorted(int(p.name[:-8]) for p in folder.glob("*.json.gz") if p.name[:-8].isdigit())


def prune(folder, now):
    for ts in snapshots(folder):
        if now - ts > KEEP_SECONDS:
            (folder / f"{ts}.json.gz").unlink()


def check_same_snapshot(a, b):
    if abs(a - b) > 300:
        raise NotReady(f"일반 물품과 재료류의 갱신 시각이 다름 ({a}, {b})")


def token():
    env = os.environ                      # 서버는 환경 변수, PC는 bnet.env
    if "BNET_ID" not in env:
        env = dict(line.strip().split("=", 1) for line in KEYS.read_text(encoding="utf-8-sig").splitlines() if "=" in line)
    auth = base64.b64encode(f"{env['BNET_ID'].strip()}:{env['BNET_SECRET'].strip()}".encode()).decode()
    req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                                 headers={"Authorization": "Basic " + auth})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def fetch(url, region, access, since=None):
    """(갱신 시각, 매물 목록). 바뀐 게 없으면 None"""
    headers = {"Authorization": "Bearer " + access, "Battlenet-Namespace": f"dynamic-forever-{region}"}
    if since:
        headers["If-Modified-Since"] = formatdate(since, usegmt=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            return int(parsedate_to_datetime(r.headers["Last-Modified"]).timestamp()), json.load(r)["auctions"]
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return None
        raise


def download(region, ruleset, house, access, have, fetch=fetch):
    """(갱신 시각, 품목별 통계). 이미 가진 자료면 None"""
    base = f"https://{region}.api.blizzard.com/data/wow/ruleset/{ruleset}/auctions/{house}"
    first = fetch(base, region, access, have[-1] if have else None)
    if not first or first[0] in have:
        return None
    second = fetch(base + "/commodities", region, access)
    check_same_snapshot(first[0], second[0])
    items = summarize(first[1] + second[1])
    if not items:
        raise RuntimeError("매물이 하나도 없는 응답")
    return first[0], items


def collect(region, ruleset, house, access):
    folder = DATA / f"{region}-{house}"
    found, result = download(region, ruleset, house, access, snapshots(folder)), "변경 없음"
    if found:
        save(folder, *found)
        result = f"저장 {len(found[1])}품목"
    prune(folder, time.time())
    return result, (snapshots(folder) or [0])[-1]


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    status, failed, fresh = {"run": time.strftime("%Y-%m-%d %H:%M:%S")}, False, False
    if sync.URL:                          # PC가 꺼져 있던 시간을 서버 자료로 채운다. 서버가 멈춰도 PC 수집은 계속한다
        try:
            status["server"] = sync.pull(DATA, [f"{r}-{h}" for r, _, h in HOUSES], time.time())
            fresh = status["server"]["received"] > 0
        except Exception as e:
            status["server"] = f"{type(e).__name__}: {e}"
    try:
        access = token()
        for region, ruleset, house in HOUSES:
            result, ts = collect(region, ruleset, house, access)
            fresh = fresh or result.startswith("저장")
            status[f"{region}-{house}"] = {"result": result, "data_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))}
    except NotReady as e:
        status["wait"] = str(e)
    except Exception as e:
        status["error"], failed = f"{type(e).__name__}: {e}", True
    if fresh:                             # 게임 폴더에 애드온 자료를 새로 쓴다
        try:
            import export_addon
            status["addon_bytes"] = export_addon.write()
        except Exception as e:
            status["addon_error"], failed = f"{type(e).__name__}: {e}", True
    try:                                  # 다음 실행(10분 뒤) 전까지 지난 자료를 이어받는다
        import backfill
        if not backfill.finished():
            write_atomic(STATUS, json.dumps(status, ensure_ascii=False, indent=1).encode())
            status["past"] = backfill.step(PAST_SECONDS)
    except Exception as e:
        status["past"] = f"{type(e).__name__}: {e}"
    write_atomic(STATUS, json.dumps(status, ensure_ascii=False, indent=1).encode())
    if sys.stdout:                        # pythonw로 실행되면 없다
        print(json.dumps(status, ensure_ascii=False))
    return failed


if __name__ == "__main__":
    sys.exit(main())
