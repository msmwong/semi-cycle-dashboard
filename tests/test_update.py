import copy
import json
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update  # noqa: E402


def daily(end=date(2026, 12, 21), days=500):
    rows = [(end - timedelta(days=i), 1000.0 - i) for i in range(days)]
    return [r for r in reversed(rows) if r[0].weekday() < 5]


class Tests(unittest.TestCase):
    def test_weekly_dates_and_current_week(self):
        rows = update.to_weekly(daily())
        self.assertEqual(rows[-1], ["2026-12-21", 1000.0])
        self.assertEqual(rows[-2], ["2026-12-18", 997.0])

    def test_short_or_empty_history_is_refused(self):
        for bad in ([], daily(days=60)):
            with self.assertRaises(ValueError):
                update.to_weekly(bad)

    def test_holiday_friday_uses_thursday_close(self):
        rows = [r for r in daily() if r[0] != date(2026, 12, 18)]
        self.assertEqual(update.to_weekly(rows)[-2], ["2026-12-18", 996.0])

    def test_missing_latest_bar_comes_from_quote(self):
        rows = [(date(2026, 12, 18), 806.37)]
        est = timezone(timedelta(hours=-5))
        close = datetime(2026, 12, 21, 16, 0, tzinfo=est)
        for when in (close, int(close.timestamp())):
            meta = {"regularMarketPrice": 800.0, "regularMarketTime": when, "gmtoffset": -18000}
            self.assertEqual(update.add_quote(rows, meta)[-1], (date(2026, 12, 21), 800.0))
        old = {"regularMarketPrice": 1.0, "regularMarketTime": datetime(2026, 12, 18, 16, tzinfo=est)}
        self.assertEqual(update.add_quote(rows, old), rows)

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
            raise OSError("down")

        def closes(symbol):
            if symbol == "^SOX":
                return daily()
            raise OSError("down")
        new = update.refresh(copy.deepcopy(old), get, closes)
        self.assertEqual(new["sox"][-1][1], 1000.0)
        self.assertEqual(new["soxPe"], old["soxPe"])
        self.assertEqual(new["stocks"], old["stocks"])
        self.assertEqual(len(new["errors"]), len(old["stocks"]) + 2)


if __name__ == "__main__":
    unittest.main()
