"""Regression: per-year resume must skip recorded-done years and record clean ones.

Before the fix, a stock that failed ANY year was retried as a whole from its
first year on every pass — 917 backlogged stocks × ~7 years × 30s each got
re-downloaded every pass (P(clean pass) ≈ 0.85^7 ≈ 32%, so ~3 passes per
stock).  Now every cleanly-fetched year is recorded in state["years_done"]
and skipped forever, so each pass makes monotonic progress per stock.

Pins:
  * skip_years years are never queried,
  * years_out receives every fully-clean year (including 0-row years),
  * a year that fails after 4 attempts is excluded and marks partial.
"""
import sys
import time as _time
from types import SimpleNamespace

sys.path.insert(0, r"F:\chain\TradingAgents")
from tradingagents.dataflows.a_stock import baostock_importer as imp
import baostock

# The 4-attempt retry loop sleeps 10+20+30+60s on a failing year — neutralize.
imp.time = SimpleNamespace(sleep=lambda s: None)

calls: list[tuple[str, int]] = []


class FakeRS:
    def __init__(self, rows, error_code="0"):
        self._rows = rows
        self._i = 0
        self.error_code = error_code
        self.error_msg = "" if error_code == "0" else "network err"

    def next(self):
        if self._i < len(self._rows):
            self._i += 1
            return True
        return False

    def get_row_data(self):
        row = self._rows[self._i - 1]
        return row


def _rows(year):
    return [[f"{year}-01-05", "1", "1", "1", "1", "100", "100"]]


def fake_query(code, fields, start_date, end_date, frequency, adjustflag):
    year = int(start_date[:4])
    calls.append((code, year))
    if year == 2024 and getattr(fake_query, "fail_2024", False):
        return FakeRS([], error_code="9")
    return FakeRS(_rows(year))


baostock.query_history_k_data_plus = fake_query

# case1: skip_years are never queried; remaining years fetch normally
calls.clear()
bars, partial = imp._fetch_bars_chunked("sh.600000", "5", None, None, {2020, 2021})
assert [y for _c, y in calls] == [2022, 2023, 2024, 2025, 2026], calls
assert partial is False and len(bars) == 5, (partial, len(bars))
print("case1 recorded-done years skipped without a query        : PASS")

# case2: years_out receives every clean year (whole range, no skips)
calls.clear()
years: list[int] = []
bars, partial = imp._fetch_bars_chunked("sh.600000", "5", None, years, None)
assert years == [2020, 2021, 2022, 2023, 2024, 2025, 2026], years
assert partial is False
print("case2 years_out records all cleanly-fetched years        : PASS")

# case3: a year failing after 4 attempts is NOT recorded and marks partial
calls.clear()
fake_query.fail_2024 = True
years3: list[int] = []
bars, partial = imp._fetch_bars_chunked("sh.600000", "5", None, years3, None)
assert 2024 not in years3 and 2025 not in years3, years3  # loop breaks at 2024
assert years3 == [2020, 2021, 2022, 2023], years3
assert partial is True
fake_query.fail_2024 = False
print("case3 failed year excluded from years_out, partial=True  : PASS")

print("ALL PASS")
