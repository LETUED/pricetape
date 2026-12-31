import gzip
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect
import server
import sync

NOW, DAY = 1798700000, 86400
STAT = [1, 1, 1, 1, 1, 5, 1]


class FakeGitHub:
    """릴리스를 폴더로 흉내 낸다"""
    def __init__(self, folder):
        self.folder, self.calls, self.fail = Path(folder), [], None

    def __call__(self, *a):
        self.calls.append(a)
        if self.fail and self.fail in a[1]:
            raise RuntimeError("GitHub 오류")
        if a[0] == "api":
            return '{"id": 1}' if "tags" in a[1] else "\n".join(p.name for p in self.folder.iterdir())
        if a[1] == "upload":
            shutil.copy(a[3], self.folder)
        if a[1] == "delete-asset":
            (self.folder / a[3]).unlink()
        return ""

    def put(self, ts):
        collect.save(self.folder, ts, {"1": STAT})
        (self.folder / f"{ts}.json.gz").rename(self.folder / f"kr-110-{ts}.json.gz")


class Base(unittest.TestCase):
    def setUp(self):
        for name in ("remote", "pc"):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            setattr(self, name, Path(tmp.name))
        self.gh = FakeGitHub(self.remote)

    def run_server(self, ts=NOW, now=NOW, rows=1):
        def fetch(url, region, access, since=None):
            self.since = since if "commodities" not in url else self.since
            return ts and (ts, [{"id": 1, "item": {"id": 1}, "quantity": 5, "unit_price": 1}] * rows)
        return server.run("me/repo", now, fetch, lambda: "token", self.gh)

    def names(self):
        return sorted(p.name for p in self.remote.iterdir())


class Server(Base):
    def test_adds_new_hour_and_drops_expired(self):
        for ts in (NOW - 31 * DAY, NOW - 29 * DAY):
            self.gh.put(ts)
        self.run_server()
        self.assertEqual(self.names(), ["index.json", f"kr-110-{NOW - 29 * DAY}.json.gz", f"kr-110-{NOW}.json.gz"])
        self.assertEqual(json.loads((self.remote / "index.json").read_text()), {"kr-110": [NOW - 29 * DAY, NOW]})
        self.assertEqual(self.since, NOW - 29 * DAY)

    def test_nothing_new_uploads_nothing(self):
        self.run_server()
        self.gh.calls.clear()
        self.assertEqual(self.run_server(ts=None), {"kr-110": "변경 없음"})
        self.run_server(ts=NOW)
        self.assertFalse([c for c in self.gh.calls if c[0] == "release"])

    def test_failures_keep_history(self):
        self.gh.put(NOW - DAY)
        with self.assertRaises(RuntimeError):
            self.run_server(rows=0)
        self.gh.fail = "upload"
        with self.assertRaises(RuntimeError):
            self.run_server()
        self.assertEqual(self.names(), [f"kr-110-{NOW - DAY}.json.gz"])


class Sync(Base):
    def pull(self):
        return sync.pull(self.pc, ["kr-110"], NOW + 7200, self.remote.as_uri() + "/")

    def test_only_missing_hours_are_received(self):
        self.gh.put(NOW - 3600)
        self.run_server()
        collect.save(self.pc / "kr-110", NOW - 3600, {"9": STAT})
        self.assertEqual(self.pull(), {"received": 1, "hours_behind": 2.0})
        self.assertEqual(self.pull()["received"], 0)
        read = lambda ts: json.loads(gzip.decompress((self.pc / "kr-110" / f"{ts}.json.gz").read_bytes()))["items"]
        self.assertEqual((read(NOW - 3600), read(NOW)), ({"9": STAT}, {"1": [1, 1, 1, 1, 1, 10, 2]}))

    def test_anything_but_numbers_is_refused(self):
        self.run_server()
        for key, s in (('1"]=os.exit()--', STAT), ("1", [1] * 6), ("1", ["1"] * 7), ("1", [-1] * 7), ("1", [True] * 7)):
            collect.save(self.remote, NOW, {key: s})
            (self.remote / f"{NOW}.json.gz").replace(self.remote / f"kr-110-{NOW}.json.gz")
            with self.assertRaises(ValueError):
                self.pull()
        self.assertFalse((self.pc / "kr-110").exists())


if __name__ == "__main__":
    unittest.main()
