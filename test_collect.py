import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect


def goods(item, qty, price, **kw):
    return {"id": 1, "item": {"id": item}, "quantity": qty, "unit_price": price, "time_left": "LONG", **kw}


class Stats(unittest.TestCase):
    def one(self, rows):
        return collect.summarize(rows)["1"]

    def test_median_follows_quantity_not_extremes(self):
        s = self.one([goods(1, 1, 100), goods(1, 98, 300), goods(1, 1, 10000)])
        self.assertEqual(s, [100, 300, 300, 300, 10000, 100, 3])

    def test_percentiles_by_hand(self):
        s = self.one([goods(1, 10, 10), goods(1, 40, 20), goods(1, 40, 30), goods(1, 10, 40)])
        self.assertEqual(s, [10, 10, 20, 30, 40, 100, 4])

    def test_single_listing(self):
        self.assertEqual(self.one([goods(1, 5, 77)]), [77, 77, 77, 77, 77, 5, 1])

    def test_buyout_is_per_stack_and_bid_only_is_ignored(self):
        rows = [{"id": 1, "item": {"id": 1}, "quantity": 4, "buyout": 400},
                {"id": 2, "item": {"id": 1}, "quantity": 1, "bid": 5}]
        self.assertEqual(self.one(rows), [100, 100, 100, 100, 100, 4, 1])

    def test_bid_only_item_is_absent(self):
        self.assertEqual(collect.summarize([{"id": 2, "item": {"id": 9}, "quantity": 1, "bid": 5}]), {})

    def test_random_suffix_is_separate_but_seller_level_is_not(self):
        def gear(price, **item):
            return {"id": 1, "item": {"id": 5, **item}, "quantity": 1, "buyout": price}
        out = collect.summarize([gear(10, bonus_lists=[7]), gear(20, bonus_lists=[8]),
                                 gear(30, context=1, modifiers=[{"type": 28, "value": 1}]),
                                 gear(40, context=1, modifiers=[{"type": 28, "value": 2}])])
        self.assertEqual(sorted(out), ["5", "5:7", "5:8"])
        self.assertEqual(out["5"][6], 2)


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_save_and_read_back(self):
        collect.save(self.dir, 1000, {"1": [1, 1, 1, 1, 1, 1, 1]})
        self.assertEqual(json.loads(gzip.decompress((self.dir / "1000.json.gz").read_bytes())),
                         {"time": 1000, "items": {"1": [1, 1, 1, 1, 1, 1, 1]}})
        self.assertEqual([p.name for p in self.dir.iterdir()], ["1000.json.gz"])

    def test_prune_removes_only_expired_snapshots(self):
        day = 86400
        for t in (0, 5 * day, 40 * day):
            collect.save(self.dir, t, {})
        (self.dir / "note.txt").write_text("x")
        collect.prune(self.dir, 40 * day)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), sorted([f"{40 * day}.json.gz", "note.txt"]))
        self.assertLess(collect.KEEP_SECONDS, 30 * day)

    def test_mismatched_halves_are_rejected(self):
        with self.assertRaises(collect.NotReady):
            collect.check_same_snapshot(1000, 1000 + 3600)
        collect.check_same_snapshot(1000, 1010)


if __name__ == "__main__":
    unittest.main()
