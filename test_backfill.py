import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backfill
import collect

NOW = 1798700000


def http(code, **headers):
    return urllib.error.HTTPError("x", code, "x", headers, None)


class Past(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.now, self.asked, self.answers = Path(tmp.name) / "past.db", NOW, [], {}

    def sleep(self, s):
        self.assertGreaterEqual(s, 1)
        self.now += s

    def download(self, item, now):
        self.asked.append(item)
        self.now += 10
        answer = self.answers.get(item, [])
        a = answer.pop(0) if answer else [(NOW // 3600 - 5, 1, 2, 3, 4, 5)]
        if isinstance(a, Exception):
            raise a
        return a

    def run_for(self, seconds, items=(1, 2, 3)):
        snap = {str(i): [i, i, i, i, i, 1, 1] for i in items}
        return backfill.run(seconds, lambda: [snap], dict, self.path, self.download, self.sleep, lambda: self.now)

    def test_resumes_and_never_asks_twice(self):
        self.assertEqual(self.run_for(15), {"done": 2, "total": 3, "failed": 0})
        self.assertEqual(self.run_for(500)["done"], 3)
        self.run_for(500)
        self.assertEqual(sorted(self.asked), [1, 2, 3])
        self.assertEqual(len(list(backfill.rows(NOW, (), self.path))), 3)

    def test_busy_site_is_retried_later_without_giving_up(self):
        self.answers = {3: [http(503)] * 8, 2: [http(404)]}
        out = self.run_for(20000)
        self.assertEqual(out, {"done": 3, "total": 3, "failed": 0})
        self.assertEqual(len(list(backfill.rows(NOW, (), self.path))), 2)

    def test_retry_after_is_respected(self):
        self.answers = {3: [http(429, **{"Retry-After": "900"})]}
        self.run_for(5000)
        self.assertGreater(self.now - NOW, 900)

    def test_broken_item_is_dropped_after_a_few_tries(self):
        self.answers = {3: [ValueError()] * 50}
        self.assertEqual(self.run_for(20000), {"done": 2, "total": 3, "failed": 1})

    def test_traded_items_come_first(self):
        with backfill.closing(backfill.open_db(self.path)) as db:
            backfill.plan(db, [{"1": [1, 1, 1, 1, 1, 9999, 1], "2:5": [9, 9, 9, 9, 9, 1, 1], "3": [2, 2, 2, 2, 2, 1, 1]}], {"3": {1: 100}, "2": {1: 50}})
            self.assertEqual([r[0] for r in db.execute("SELECT item FROM todo ORDER BY rank")], [2, 3, 1])

    def test_expired_and_collected_hours_are_left_out(self):
        with backfill.closing(backfill.open_db(self.path)) as db:
            hour = NOW // 3600
            backfill.store(db, 1, [(hour - 31 * 24, 1, 1, 1, 1, 1), (hour - 2, 7, 8, 9, 5, 4), (hour - 1, 1, 1, 1, 1, 1)])
        self.assertEqual(list(backfill.rows(NOW, {hour - 1}, self.path)), [("1", hour - 2, [7, 8, 9, 0, 0, 5, 4])])
        with backfill.closing(backfill.open_db(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM past").fetchone()[0], 2)

    def test_convert(self):
        p = {"ts": "2026-12-31T09:13:09Z", "min_unit": 1, "p10_unit": 2, "median_unit": 3, "quantity": 4, "listings": 5}
        self.assertEqual(backfill.convert([p, {**p, "p10_unit": None}]), [(1798708389 // 3600, 1, 2, 3, 4, 5)])


if __name__ == "__main__":
    unittest.main()
