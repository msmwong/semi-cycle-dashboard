import copy
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update  # noqa: E402


def yahoo(n=60, offset=-18000, last=None):
    monday = datetime(2026, 12, 21, tzinfo=timezone.utc) - timedelta(seconds=offset)
    ts = [int((monday - timedelta(weeks=n - 1 - i)).timestamp()) for i in range(n)]
    trade = int((monday + timedelta(hours=16)).timestamp())
    closes = [100.0 + i for i in range(n)]
    closes[3] = None
    return {"chart": {"result": [{"meta": {"gmtoffset": offset, "regularMarketTime": trade},
            "timestamp": ts + [trade], "indicators": {"quote": [{"close": closes + [last or 500.0]}]}}]}}


class Tests(unittest.TestCase):
    def test_weekly_dates_and_current_week(self):
        for offset in (-18000, 32400):
            rows = update.parse_yahoo(yahoo(offset=offset))
            self.assertEqual(rows[-1], ["2026-12-21", 500.0])
            self.assertEqual(rows[-2][0], "2026-12-18")
            self.assertEqual(len(rows), 59)

    def test_pe_uses_open_series_only(self):
        p = {"sectors": {"x": {"ticker": "SOX", "series": [{"date": "2011-01-07", "value": 1}],
                               "forwardOwn": [{"date": "2026-12-18", "value": 13.61}]}}}
        self.assertEqual(update.parse_pe(p), [["2026-12-18", 13.61]])

    def test_periods(self):
        self.assertEqual(update.parse_period("3 Dec 2025"), "2025-12-03")
        self.assertEqual(update.parse_period("Nov 2026"), "2026-11-15")
        self.assertIsNone(update.parse_period("week of 7 Dec 2026"))

    def test_failed_sources_keep_old_values(self):
        old = json.loads((ROOT / "data/data.json").read_text())

        def get(url):
            if "SOX" in url:
                return yahoo()
            raise OSError("down")
        new = update.refresh(copy.deepcopy(old), get)
        self.assertEqual(new["sox"][-1][1], 500.0)
        self.assertEqual(new["soxPe"], old["soxPe"])
        self.assertEqual(new["stocks"], old["stocks"])
        self.assertEqual(len(new["errors"]), len(old["stocks"]) + 2)


if __name__ == "__main__":
    unittest.main()
