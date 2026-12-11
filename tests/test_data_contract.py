"""驗證實際產生的 data/data.js 符合資料格式。需先執行 scripts/build_data.py。"""
import json
import unittest
from pathlib import Path

DATA_JS = Path(__file__).resolve().parents[1] / "data" / "data.js"
PREFIX = "window.BOARD_DATA = "


class DataContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = DATA_JS.read_text(encoding="utf-8")
        assert text.startswith(PREFIX), "data.js 開頭不是 window.BOARD_DATA = "
        cls.data = json.loads(text[len(PREFIX):].rstrip().rstrip(";"))

    def test_eight_companies_with_unique_ids(self):
        ids = [c["id"] for c in self.data["companies"]]
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(set(ids)), 8)

    def test_series_dates_strictly_ascending_and_long_enough(self):
        for c in self.data["companies"]:
            dates = [p["date"] for p in c["series"]]
            self.assertGreaterEqual(len(dates), 100, c["id"])
            self.assertEqual(dates, sorted(set(dates)), c["id"])

    def test_all_series_end_on_same_date(self):
        ends = {c["series"][-1]["date"] for c in self.data["companies"]}
        self.assertEqual(len(ends), 1)

    def test_scores_and_models_are_sane(self):
        for c in self.data["companies"]:
            for p in c["series"]:
                self.assertIsInstance(p["score"], float)
                self.assertTrue(800 <= p["score"] <= 2500, (c["id"], p))
                self.assertTrue(p["model"].strip(), (c["id"], p))

    def test_events_inside_range(self):
        first = min(c["series"][0]["date"] for c in self.data["companies"])
        last = self.data["companies"][0]["series"][-1]["date"]
        for e in self.data["events"]:
            self.assertTrue(first <= e["date"] <= last, e)

    def test_source_attribution_present(self):
        self.assertEqual(self.data["source"]["license"], "CC-BY-4.0")
        self.assertTrue(self.data["source"]["url"].startswith("https://"))


if __name__ == "__main__":
    unittest.main()
