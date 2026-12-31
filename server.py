"""GitHub Actions에서 실행된다. 새 시세를 'data' 릴리스에 파일로 더하고 30일이 지난 파일을 지운다.

기존 파일은 건드리지 않으므로 도중에 실패해도 기록이 사라지지 않는다. git에는 시세를 넣지 않는다(기록에 영원히 남음).
"""
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import collect

TAG = "data"
NAME = re.compile(r"(.+)-(\d+)\.json\.gz")


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def assets(repo, gh=gh):
    release = json.loads(gh("api", f"repos/{repo}/releases/tags/{TAG}"))["id"]
    lines = gh("api", "--paginate", f"repos/{repo}/releases/{release}/assets?per_page=100",
               "--jq", '.[] | select(.state == "uploaded") | .name')
    return set(lines.split())


def times(names, house):
    return sorted(int(m[2]) for m in map(NAME.fullmatch, names) if m and m[1] == house)


def run(repo, now, fetch=collect.fetch, token=collect.token, gh=gh):
    names, access, report = assets(repo, gh), token(), {}
    before = set(names)
    with tempfile.TemporaryDirectory() as tmp:
        for region, ruleset, house in collect.HOUSES:
            key = f"{region}-{house}"
            have = times(names, key)
            found = collect.download(region, ruleset, house, access, have, fetch)
            report[key] = "변경 없음"
            if found:
                ts, items = found
                collect.save(Path(tmp), ts, items)
                path = (Path(tmp) / f"{ts}.json.gz").rename(Path(tmp) / f"{key}-{ts}.json.gz")
                gh("release", "upload", TAG, str(path), "--repo", repo, "--clobber")
                names.add(path.name)
                report[key] = f"저장 {ts}, {len(items)}품목"
        for name in sorted(names):
            m = NAME.fullmatch(name)
            if m and now - int(m[2]) > collect.KEEP_SECONDS:
                gh("release", "delete-asset", TAG, name, "--repo", repo, "--yes")
                names.discard(name)
        if names != before or "index.json" not in names:
            index = Path(tmp) / "index.json"
            index.write_text(json.dumps({f"{r}-{h}": times(names, f"{r}-{h}") for r, _, h in collect.HOUSES}))
            gh("release", "upload", TAG, str(index), "--repo", repo, "--clobber")
    return report


if __name__ == "__main__":
    for attempt in range(3):
        try:
            print(run(os.environ["GITHUB_REPOSITORY"], time.time()))
            break
        except collect.NotReady as e:     # 두 목록이 갱신되는 중이면 잠깐 뒤에 맞는다
            print(e)
            time.sleep(60)
