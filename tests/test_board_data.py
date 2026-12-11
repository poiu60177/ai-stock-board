"""board_data 的單元測試（只用標準函式庫）。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import board_data as bd  # noqa: E402

COMPANY_IDS = [c["id"] for c in bd.COMPANIES]


def row(org, model, rating, date):
    return {
        "organization": org,
        "model_name": model,
        "rating": rating,
        "leaderboard_publish_date": date,
    }


def full_day(date, rating=1400.0):
    """每家公司各一列，用來湊出合法的完整資料。"""
    return [row(cid, f"{cid}-model", rating, date) for cid in COMPANY_IDS]


class TopByCompanyDate(unittest.TestCase):
    def test_picks_highest_rating_per_company_per_day(self):
        rows = [
            row("openai", "a", 1400, "2025-01-01"),
            row("openai", "b", 1450, "2025-01-01"),
            row("openai", "c", 1300, "2025-01-01"),
        ]
        best = bd.top_by_company_date(rows)
        self.assertEqual(best["openai"]["2025-01-01"], (1450, "b"))

    def test_ignores_unknown_and_empty_org(self):
        rows = [
            row("", "x", 1500, "2025-01-01"),
            row("someone", "y", 1600, "2025-01-01"),
        ]
        best = bd.top_by_company_date(rows)
        self.assertTrue(all(not v for v in best.values()))

    def test_ignores_none_rating(self):
        rows = [row("openai", "a", None, "2025-01-01")]
        best = bd.top_by_company_date(rows)
        self.assertEqual(best["openai"], {})


class BuildSeries(unittest.TestCase):
    def test_carries_forward_when_company_missing_on_a_date(self):
        best = {"openai": {"2025-01-01": (1400, "a"), "2025-01-15": (1410, "b")}}
        dates = ["2025-01-01", "2025-01-08", "2025-01-15"]
        series = bd.build_series(best, dates)["openai"]
        self.assertEqual([p["score"] for p in series], [1400, 1400, 1410])
        self.assertEqual([p["model"] for p in series], ["a", "a", "b"])

    def test_no_points_before_first_appearance(self):
        best = {"xai": {"2025-01-08": (1300, "g")}}
        dates = ["2025-01-01", "2025-01-08", "2025-01-15"]
        series = bd.build_series(best, dates)["xai"]
        self.assertEqual([p["date"] for p in series], ["2025-01-08", "2025-01-15"])


class BuildPayload(unittest.TestCase):
    def test_raises_on_empty_rows(self):
        with self.assertRaises(ValueError):
            bd.build_payload([], "2026-01-01T00:00:00Z")

    def test_raises_when_company_has_no_data(self):
        rows = [row("openai", "a", 1400, "2025-01-01")]
        with self.assertRaisesRegex(ValueError, "anthropic"):
            bd.build_payload(rows, "2026-01-01T00:00:00Z")

    def test_events_limited_to_date_range(self):
        rows = full_day("2025-05-01") + full_day("2025-06-01")
        payload = bd.build_payload(rows, "2026-01-01T00:00:00Z")
        self.assertEqual([e["date"] for e in payload["events"]], ["2025-05-16"])

    def test_scores_rounded_to_one_decimal(self):
        rows = full_day("2025-01-01")
        rows[0] = row("openai", "m", 1400.06, "2025-01-01")
        payload = bd.build_payload(rows, "2026-01-01T00:00:00Z")
        openai = next(c for c in payload["companies"] if c["id"] == "openai")
        self.assertEqual(openai["series"][0]["score"], 1400.1)

    def test_shape_and_company_order(self):
        payload = bd.build_payload(full_day("2025-01-01"), "2026-01-01T00:00:00Z")
        self.assertEqual([c["id"] for c in payload["companies"]], COMPANY_IDS)
        self.assertEqual(payload["generatedAt"], "2026-01-01T00:00:00Z")
        self.assertEqual(payload["source"]["license"], "CC-BY-4.0")

    def test_company_colors_are_unique(self):
        colors = [c["color"] for c in bd.COMPANIES]
        self.assertEqual(len(set(colors)), len(colors))


class RenderDataJs(unittest.TestCase):
    def test_prefix_suffix_and_roundtrip(self):
        payload = {"x": "頻率", "n": [1, 2]}
        text = bd.render_data_js(payload)
        prefix = "window.BOARD_DATA = "
        self.assertTrue(text.startswith(prefix))
        self.assertTrue(text.endswith(";\n"))
        self.assertIn("頻率", text)  # 不可被 \u 跳脫
        self.assertEqual(json.loads(text[len(prefix):-2]), payload)


class WriteAtomic(unittest.TestCase):
    def test_writes_replaces_and_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "sub" / "data.js"
            bd.write_atomic(target, "第一版\n")
            bd.write_atomic(target, "第二版\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "第二版\n")
            self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
