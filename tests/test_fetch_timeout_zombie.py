"""Regression: a timed-out fetch must not leave a zombie on the shared socket.

Root cause of the 2026-10 slowdown: `_run_with_timeout` abandoned the worker
thread on timeout, but that worker kept using the *shared* baostock socket.
The main loop then reconnected and issued the next stock's query, and the two
response streams interleaved -> UnicodeDecodeError (1,160 events, every single
one immediately after a *different* stock timed out; 0 same-stock).

Fix pinned here:
  * a worker that unwinds after the timeout but within the grace period yields
    _TIMEOUT_SENTINEL (safe: no zombie left),
  * a worker that never unwinds raises BaoStockStuck (caller exits cleanly),
  * the shared fetch lock is always released afterwards,
  * the socket is force-closed on timeout to unblock the worker.
"""
import sys
import threading
import time

sys.path.insert(0, r"F:\chain\TradingAgents")
from tradingagents.dataflows.a_stock import baostock_importer as imp

# Speed up the grace period for the test.
imp._BS_TIMEOUT_GRACE = 2.0
closed = {"n": 0}
imp._force_close_socket = lambda: closed.__setitem__("n", closed["n"] + 1)


def case_fast():
    got = imp._run_with_timeout(lambda _: ("ok", False), None, 5)
    assert got == ("ok", False), got
    assert imp._BS_FETCH_LOCK.locked() is False, "lock leaked on fast path"
    print("case1 fast worker returns value, lock released        : PASS")


def case_unwinds_in_grace():
    def slow(_):
        time.sleep(0.8)
        return ("late", False)

    got = imp._run_with_timeout(slow, None, 0.2)
    assert got is imp._TIMEOUT_SENTINEL, got
    assert closed["n"] >= 1, "socket was not force-closed on timeout"
    assert imp._BS_FETCH_LOCK.locked() is False, "lock leaked"
    print("case2 timeout but worker unwinds -> sentinel, sock closed: PASS")


def case_never_unwinds():
    def hang(_):
        time.sleep(60)

    try:
        imp._run_with_timeout(hang, None, 0.2)
    except imp.BaoStockStuck:
        assert imp._BS_FETCH_LOCK.locked() is False, "lock leaked"
        print("case3 worker never unwinds -> BaoStockStuck, lock freed: PASS")
        return
    raise AssertionError("expected BaoStockStuck")


def case_lock_serialises():
    """While one fetch holds the lock, another import_stock_bs must wait."""
    order = []

    def slow_fetch(bs_code, freq, sink=None, years_out=None, skip_years=None):
        order.append("fetch-start")
        time.sleep(0.5)
        return ([], False)

    orig = imp._fetch_bars_chunked
    imp._fetch_bars_chunked = slow_fetch
    try:
        t = threading.Thread(target=lambda: imp.import_stock_bs("sh.600000", "15", None, None))
        t.start()
        time.sleep(0.1)
        assert imp._BS_FETCH_LOCK.locked() is True, "fetch did not hold the lock"
        # Simulate the main loop reaching the next stock while the first is live.
        blocked = imp._BS_FETCH_LOCK.acquire(timeout=0.1)
        assert blocked is False, "lock was not exclusive — zombie could corrupt next stock"
        t.join(5)
        order.append("second-probe-done")
    finally:
        imp._fetch_bars_chunked = orig
    assert not imp._BS_FETCH_LOCK.locked(), "lock leaked"
    print("case4 lock is exclusive for the whole fetch             : PASS")


def case_salvage_on_timeout():
    """A timed-out fetch must persist the years it already completed."""
    captured = {}

    def fetch_with_progress(bs_code, freq, sink=None, years_out=None, skip_years=None):
        # Two years complete, then wedge past the wall.
        sink.extend([
            {"date": "2020-01-02", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1, "amount": 1},
            {"date": "2021-01-04", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1, "amount": 1},
        ])
        if years_out is not None:
            years_out.extend([2020, 2021])
        time.sleep(0.8)
        return ([], False)

    def fake_write(ticker, data_type, param_hash, bars, pool):
        captured["n"] = len(bars)
        captured["ticker"] = ticker
        return True, len(bars)

    orig_fetch, orig_write, orig_to = imp._fetch_bars_chunked, imp._write_bars_pg, imp._BS_STOCK_TIMEOUT
    imp._fetch_bars_chunked = fetch_with_progress
    imp._write_bars_pg = fake_write
    imp._BS_STOCK_TIMEOUT = 0.3
    try:
        status, bars, years_ok = imp.import_stock_bs("sh.600000", "15", None, None)
    finally:
        imp._fetch_bars_chunked, imp._write_bars_pg, imp._BS_STOCK_TIMEOUT = orig_fetch, orig_write, orig_to
    assert status == "partial", f"expected partial, got {status}"
    assert captured.get("n") == 2, f"salvaged {captured.get('n')} bars, expected 2"
    assert years_ok == [2020, 2021], f"expected salvaged years recorded, got {years_ok}"
    print("case5 timeout persists already-fetched years as partial : PASS")


case_fast()
case_unwinds_in_grace()
case_never_unwinds()
case_lock_serialises()
case_salvage_on_timeout()
print("ALL PASS")
