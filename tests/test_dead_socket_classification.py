"""Regression: a dead shared socket must be classified "failed" (-> reconnect).

Before the fix, `_fetch_bars_chunked` returning ([], partial=True) — the
signature of "the first year-query already failed", i.e. the shared session
socket is dead — was reported as "partial" by import_stock_bs.  The main loop
only reconnects on "failed", so every subsequent stock kept reusing the same
dead socket while a fresh login worked instantly (observed: 15:50-16:40 on
2026-10-04, ~50 min idle with `BaoStock reconnected` absent from the log).

This pins the classification:
  ([], True)  -> "failed"   (dead socket; caller reconnects)
  ([], False) -> "empty"    (query succeeded, genuinely no data)
"""
import sys

sys.path.insert(0, r"F:\chain\TradingAgents")
from tradingagents.dataflows.a_stock import baostock_importer as imp


def _status_for(fake_result):
    orig = imp._run_with_timeout
    imp._run_with_timeout = lambda fn, pool, timeout: fake_result
    try:
        status, bars, _years = imp.import_stock_bs("sh.600000", "15", None, None)
        return status, bars
    finally:
        imp._run_with_timeout = orig


s1 = _status_for(([], True))
assert s1 == ("failed", 0), f"dead socket -> expected ('failed',0), got {s1}"
print("case1 first-year failure ([], True)  -> 'failed' : PASS")

s2 = _status_for(([], False))
assert s2 == ("empty", 0), f"genuinely empty -> expected ('empty',0), got {s2}"
print("case2 no data but query OK ([], False) -> 'empty'  : PASS")

print("ALL PASS")
