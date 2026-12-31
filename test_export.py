import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_addon as ex
import sales

H = 3600
T = 1798305186 // H * H          # 2026-12-27 02:00 KST


def row(p10, qty=100, n=9):
    return [p10 - 1, p10, p10 + 10, p10 + 20, p10 + 30, qty, n]


def build(snaps, *args, **kw):
    return ex.build([(ts, lambda items=items: items) for ts, items in snaps], *args, **kw)


class Export(unittest.TestCase):
    def test_base36(self):
        self.assertEqual([ex.b36(x) for x in (0, 35, 36, 3655)], ["0", "z", "10", "2tj"])

    def test_hours_leave_gaps_empty_and_later_snapshot_wins(self):
        out = build([(T - 2 * H, {"1": row(50)}), (T + 60, {"1": row(60)}), (T + 780, {"1": row(70)})], {}, {})
        self.assertEqual((out["base"], out["hours"]), (T // H - 2, 3))
        hourly = out["items"]["1"].split("|")[0].split(";")
        self.assertEqual(hourly[1], "")
        self.assertEqual([int(x, 36) for x in hourly[2].split(",")], row(70))

    def test_daily_candle_uses_p10_and_kst_day(self):
        midnight = (T + 9 * H) // 86400 * 86400 - 9 * H
        out = build([(midnight - H, {"1": row(10)}), (midnight, {"1": row(50, 100)}),
                        (midnight + H, {"1": row(90, 300)}), (midnight + 2 * H, {"1": row(40, 200)})], {}, {})
        self.assertEqual(out["days"], 2)
        days = [[int(x, 36) for x in d.split(",")] for d in out["items"]["1"].split("|")[1].split(";")]
        self.assertEqual(days, [[10, 10, 10, 10, 100], [50, 90, 40, 40, 200]])

    def test_variants_are_merged_to_lowest_price_and_marked(self):
        out = build([(T, {"5:7": [10, 11, 12, 13, 14, 2, 1], "5:8": [6, 7, 8, 9, 10, 3, 2]})], {}, {})
        self.assertEqual(list(out["items"]), ["5"])
        self.assertTrue(out["items"]["5"].startswith("*"))
        hourly, daily, _ = out["items"]["5"][1:].split("|")
        self.assertEqual([int(x, 36) for x in hourly.split(",")], [6, 0, 0, 0, 14, 5, 3])
        self.assertEqual([int(x, 36) for x in daily.split(",")], [6, 6, 6, 6, 5])

    def test_every_item_gets_hours(self):
        out = build([(T, {str(i): row(100, qty=i) for i in range(1, 2001)})], {}, {})
        self.assertEqual(sum(1 for v in out["items"].values() if v.split("|")[0]), 2000)

    def test_repeats_are_marked_but_not_across_a_gap(self):
        out = build([(T - i * H, {"1": row(50)}) for i in (4, 3, 1, 0)], {}, {})
        hourly = out["items"]["1"].split("|")[0].split(";")
        self.assertEqual([hourly[1], hourly[2], hourly[4]], ["=", "", "="])
        self.assertEqual(hourly[0], hourly[3])

    def test_sales_line_up_by_day(self):
        out = build([(T, {"1": row(70), "2": row(70), "3": row(70)})], {}, {"1": {100: 36, 102: 0}, "2": {101: 5}, "9": {102: 7}})
        self.assertEqual(out["soldday"], 100)
        self.assertEqual([out["items"][k].split("|")[2] for k in "123"], ["10;;0", ";5;", ""])
        self.assertNotIn("9", out["items"])

    def test_past_fills_earlier_hours(self):
        out = build([(T, {"1": row(70)})], [("1", T // H - 1, row(30)), ("1", T // H + 1, row(1))], {})
        hourly = out["items"]["1"].split("|")[0].split(";")
        self.assertEqual([int(h.split(",")[1], 36) for h in hourly], [30, 70])

    def test_unknown_quantity_does_not_lower_the_average(self):
        noon = (T + 9 * H) // 86400 * 86400 + 3 * H
        out = build([(noon, {"1": row(70, 100)})], [("1", noon // H - 1, [50, 60, 0, 0, 0, 0, 4]), ("2", noon // H - 1, [5, 6, 0, 0, 0, 0, 4])], {})
        day = lambda k: [int(x, 36) for x in out["items"][k].split("|")[1].split(";")[-1].split(",")]
        self.assertEqual((day("1"), day("2")), ([60, 70, 60, 70, 100], [6, 6, 6, 6, 0]))

    def test_past_of_mixed_gear_uses_lowest(self):
        out = build([(T, {"5:7": [10, 11, 12, 13, 14, 2, 1]})], [("5", T // H - 1, [6, 9, 9, 0, 0, 3, 2])], {})
        self.assertEqual(out["items"]["5"].split("|")[0], "*6,0,0,0,0,3,2;a,0,0,0,e,2,1")

    def test_hours_are_limited_to_seven_days_and_days_to_thirty(self):
        out = build([(T, {"1": row(70)})], [("1", T // H - 29 * 24, row(30)), ("1", T // H - 40 * 24, row(9))], {})
        self.assertEqual((out["hours"], out["days"]), (1, 30))

    def test_file_has_only_data(self):
        text = ex.render(build([(T, {"1": row(70)})], {}, {}), 5)
        self.assertRegex(text, r'^PriceTapeData=\{version=2,house="kr-110",time=\d+,written=5,base=\d+,hours=1,offset=32400,day=\d+,days=1,soldday=\d+,items=\{\n\["1"\]="[0-9a-z,;|*]+"\n\}\}\n$')


class Sales(unittest.TestCase):
    def test_last_seven_days_from_tsm_log(self):
        now, day = T, (T + 9 * H) // 86400
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "market.db"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE obs (ah_time INTEGER, region_time INTEGER, id INTEGER, soldPerDay INTEGER, PRIMARY KEY (ah_time, id))")
            for back in range(10):
                t = now - back * 86400
                db.executemany("INSERT INTO obs VALUES (?,?,?,?)", [(t, t - 60, 1, 1000 * (back + 1)), (t, t - 60, 2, 0), (t, t - 60, 3, None)])
            db.commit()
            db.close()
            out = sales.load(now, path)
        self.assertEqual(out["1"], {day - b: 100 * (b + 1) for b in range(7)})
        self.assertEqual((set(out["2"].values()), "3" in out), ({0}, False))

    def test_past_prices_skip_what_is_already_known(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "market.db"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE obs (ah_time INTEGER, id INTEGER, minBuyout INTEGER, marketValueRecent INTEGER, numAuctions INTEGER, PRIMARY KEY (ah_time, id))")
            for hours in (1, 2, 31 * 24):
                db.executemany("INSERT INTO obs VALUES (?,?,?,?,?)", [(T - hours * H, 1, 10, 12, 3), (T - hours * H, 2, 10, None, 3), (T - hours * H, 3, 10, 9, 3), (T - hours * H, 4, None, None, 0)])
            db.commit()
            db.close()
            out = list(sales.past(T, {T // H - 1}, {3}, path))
        self.assertEqual(out, [("1", T // H - 2, [10, 12, 0, 0, 0, 0, 3]), ("2", T // H - 2, [10, 10, 0, 0, 0, 0, 3])])
        self.assertEqual(list(sales.past(T, set(), set(), Path("none.db"))), [])

    def test_no_tsm_log(self):
        self.assertEqual(sales.load(T, Path("none.db")), {})


if __name__ == "__main__":
    unittest.main()
