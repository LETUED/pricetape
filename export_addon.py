"""모아 둔 통계를 애드온이 읽는 Data.lua로 만든다. 품목마다 "시간별|하루봉|판매량" 한 줄.

칸은 ;로 나누고 값은 36진수. 빈칸은 자료 없음, =는 바로 앞 칸과 같음(전 품목을 담아도 작게 하려고).
"""
import gzip
import json
import time
from collections import defaultdict
from itertools import chain
from pathlib import Path

import backfill
import collect
import sales

ADDONS = Path(r"D:\World of Warcraft\_forever_\Interface\AddOns")
SLOTS = 3
HOUSE = "kr-110"
KST = 9 * 3600
HOURS, DAYS = 7 * 24, 30
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def b36(n):
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = DIGITS[r] + out
        if not n:
            return out


def pack(rows, first, last):
    out, before = [], None
    for i in range(first, last + 1):
        row = rows.get(i)
        out.append("" if row is None else "=" if row == before else ",".join(map(b36, row)))
        before = row
    return ";".join(out)


def merge_variants(items):
    """옵션이 갈리는 장비는 한 줄로 합친다. 섞인 값의 백분위는 뜻이 없어 0으로 둔다"""
    groups = defaultdict(list)
    for key, s in items.items():
        groups[key.split(":")[0]].append((key, s))
    out, mixed = {}, set()
    for item, rows in groups.items():
        if len(rows) == 1 and ":" not in rows[0][0]:
            out[item] = rows[0][1]
        else:
            mixed.add(item)
            v = [s for _, s in rows]
            out[item] = [min(s[0] for s in v), 0, 0, 0, max(s[4] for s in v), sum(s[5] for s in v), sum(s[6] for s in v)]
    return out, mixed


def build(snaps, past, sold):
    """snaps: (시각, 품목별 통계를 돌려주는 함수)를 시간순으로. past: snaps에 없는 시각의 (품목, 시, 통계).

    30일이면 700개가 넘어 한꺼번에 올리면 메모리를 1GB 넘게 쓰므로 하나씩 읽고 버린다.
    """
    end = snaps[-1][0]
    last_hour, last_day = end // 3600, (end + KST) // 86400
    first_hour, first_day = last_hour - HOURS + 1, last_day - DAYS + 1
    hourly, daily, mixed = defaultdict(dict), defaultdict(dict), set()

    def add(item, hour, s, mix):
        if hour >= first_hour:
            hourly[item][hour] = s
        day, price = (hour * 3600 + KST) // 86400, s[0] if mix else s[1]
        if day < first_day or not price:
            return
        c = daily[item].get(day)
        if not c:
            daily[item][day] = [price, price, price, price, s[5], s[5] > 0, hour, hour]
            return
        c[1], c[2], c[4], c[5] = max(c[1], price), min(c[2], price), c[4] + s[5], c[5] + (s[5] > 0)
        if hour < c[6]:
            c[0], c[6] = price, hour
        if hour >= c[7]:
            c[3], c[7] = price, hour

    for ts, read in snaps:
        items, mix = merge_variants(read())
        mixed |= mix
        for item, s in items.items():
            add(item, ts // 3600, s, item in mix)
    for item, hour, s in past:            # 옵션이 섞이는지는 위에서 직접 모은 자료로만 알 수 있어 뒤에 더한다
        if hour <= last_hour:
            mix = item in mixed
            add(item, hour, [s[0], 0, 0, 0, 0, *s[5:]] if mix else s, mix)

    base = min((min(h) for h in hourly.values()), default=last_hour)
    day0 = min((min(d) for d in daily.values()), default=last_day)
    sold_days = [d for days in sold.values() for d in days]
    sold0, sold1 = (min(sold_days), max(sold_days)) if sold_days else (last_day, last_day)
    out = {}
    for item, days in daily.items():
        hours = hourly.get(item)
        out[item] = (("*" if item in mixed else "") + (pack(hours, base, last_hour) if hours else "") + "|"
                     + pack({d: [*c[:4], c[4] // max(1, c[5])] for d, c in days.items()}, day0, last_day) + "|"
                     + (pack({d: [v] for d, v in sold[item].items()}, sold0, sold1) if item in sold else ""))
    return {"time": end, "base": base, "hours": last_hour - base + 1, "day": day0, "days": last_day - day0 + 1, "soldday": sold0, "items": out}


def render(data, written):
    rows = ",\n".join(f'["{k}"]="{v}"' for k, v in data["items"].items())
    return (f'PriceTapeData={{version=2,house="{HOUSE}",time={data["time"]},written={written},base={data["base"]},'
            f'hours={data["hours"]},offset={KST},day={data["day"]},days={data["days"]},soldday={data["soldday"]},items={{\n{rows}\n}}}}\n')


def reader(path):
    return lambda: json.loads(gzip.decompress(path.read_bytes()))["items"]


def write():
    folder = collect.DATA / HOUSE
    snaps = [(t, reader(folder / f"{t}.json.gz")) for t in collect.snapshots(folder)]
    if not snaps:
        return
    now = int(time.time())
    have = {t // 3600 for t, _ in snaps}
    past = chain(backfill.rows(now, have), sales.past(now, have, backfill.received()))
    text = render(build(snaps, past, sales.load(now)), now).encode()
    for slot in range(1, SLOTS + 1):
        target = ADDONS / f"PriceTape_Data{slot}"
        if target.is_dir():
            try:
                collect.write_atomic(target / "Data.lua", text)
            except PermissionError:
                pass                      # 게임이 읽는 순간이면 다음 실행에서 다시 쓴다
    return len(text)


if __name__ == "__main__":
    print(write())
