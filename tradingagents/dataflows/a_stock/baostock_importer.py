"""BaoStock minute-data importer — imports 5/15/30/60min for all A-shares.

BaoStock provides free historical minute data going back to 2020-01-01 (~6 years).

Hardened against the three failure modes observed in production:
  1. Proxy TUN fake-IP DNS blackholes the server host → resolve real IP via DoH.
  2. baostock's send_msg() swallows exceptions and busy-loops on dead sockets
     → patched send_msg with size cap, deadline, and raising behavior.
  3. Connection death mid-run silently marked stocks complete with 0 bars
     → failed fetches are retried with reconnect and never marked complete;
     ``--rebuild`` recovers state from PG ground truth.

Usage::

    python -m tradingagents.dataflows.a_stock.baostock_importer
    python -m tradingagents.dataflows.a_stock.baostock_importer --intervals 5,15
    python -m tradingagents.dataflows.a_stock.baostock_importer --status
    python -m tradingagents.dataflows.a_stock.baostock_importer --rebuild
"""

from __future__ import annotations

import argparse
import atexit
import errno
import json
import logging
import os
import select as _select
import signal
import socket
import sys
import threading
import time
import zlib
from datetime import datetime
from pathlib import Path

import baostock as bs
from tradingagents.cache.manager import _get_pg_pool
from tradingagents.dataflows.a_stock.worker_runtime import (
    AlreadyRunning,
    InstanceLock,
    log_handlers,
)

logger = logging.getLogger(__name__)

# BaoStock's sockets have NO timeout — a dead server blocks forever (the
# historical "process alive, progress frozen" stalls). Force a global timeout
# so hangs surface as exceptions that the reconnect logic can handle. This also
# bounds baostock's internal login() connect() call.
socket.setdefaulttimeout(20)

# How long to defer when BaoStock is unreachable at startup (login refused /
# timed out).  A hot restart loop here just burns the supervisor's hourly cap in
# minutes during an upstream outage, so back off first and exit cleanly instead.
INITIAL_LOGIN_BACKOFF = 300  # seconds

# Minimum seconds between BaoStock logins.  A healthy run logs in once and then
# fetches thousands of stocks, so this is normally a no-op; it only bites when
# something would otherwise issue a burst of logins — the pattern that got the
# IP rate-limited.
LOGIN_MIN_INTERVAL = 60  # seconds
_last_login_ts = 0.0

# Adaptive per-stock pacing (additive-increase / multiplicative-decrease).
# BaoStock throttles by dropping connections once the request rate is too high:
# at ~430 stocks/hour it served happily for ~90 minutes and then collapsed to
# ~6 successes per 10 minutes for hours.  ~175/hour has run for many hours
# without complaint.  So: widen the gap on any degraded stock, ease off slowly
# while clean, and settle at the fastest rate the server actually tolerates.
PACING_MIN = 10.0          # seconds between stock fetches (lower bound)
PACING_MAX = 60.0          # upper bound
PACING_GROWTH = 2.0        # multiply the gap by this on a degraded stock
PACING_DECAY = 0.85        # multiply by this on a clean stock
DEEP_BACKOFF_SECONDS = 600  # first sustained-throttle pause (10 min)
DEEP_BACKOFF_MAX = 3600     # cap: during a long penalty window probe at most hourly
DEEP_BACKOFF_STREAK = 8     # degraded stocks in a row that triggers it

# BaoStock frequency → (PG data_type, param_hash, tdengine stable, tdengine prefix, baostock name)
INTERVAL_MAP = {
    "5":  ("kline_5min",  "5min",  "st_stock_5min",  "st_5min",  "5min"),
    "15": ("kline_15min", "15min", "st_stock_15min", "st_15min", "15min"),
    "30": ("kline_30min", "30min", "st_stock_30min", "st_30min", "30min"),
    "60": ("kline_60min", "60min", "st_stock_60min", "st_60min", "60min"),
}

# 2020-01-01 to present = 6+ years of data
START_DATE = "2020-01-01"
END_DATE = "2026-09-10"

# Minute series are expected from this year onward. kline_daily goes back to
# 2014, so a 2016-listed stock still has daily history from 2016 — capping at
# 2020 keeps "complete" meaning "has the full minute window we asked for"
# instead of demanding minute bars from before this import ever ran.
MINUTE_HISTORY_START = int(START_DATE[:4])

PROGRESS_DIR = Path(__file__).parent / ".baostock_progress"

# The proxy environment (TUN fake-IP DNS) breaks plain DNS for
# public-api.baostock.com; resolve the real IP over DoH at startup.
BAOSTOCK_HOST = "public-api.baostock.com"
BAOSTOCK_FALLBACK_IP = "114.94.20.42"  # last known-good A record


def _progress_file(interval: str) -> Path:
    return PROGRESS_DIR / f"bs_{interval}min_state.json"


def _completion_marker() -> Path:
    """Marker written when every requested interval has finished.

    The supervisor reads it so it does not re-run this finite backfill forever;
    it stores the interval list, so a changed ``--intervals`` starts a new run.
    """
    return PROGRESS_DIR / ".import_complete"


def get_all_tickers_bs() -> list[str]:
    """Get all A-share tickers from BaoStock (format: sh.600519)."""
    import baostock as bs

    rs = bs.query_all_stock(day=END_DATE)
    tickers = []
    while rs.error_code == '0' and rs.next():
        row = rs.get_row_data()
        code = row[0]  # e.g. "sh.600519"
        # Filter: only A-shares (sh.6xxxxx, sz.0xxxxx, sz.3xxxxx);
        # exclude sz.399xxx market indexes
        if code.startswith("sz.399"):
            continue
        if (code.startswith("sh.6") or code.startswith("sz.0") or code.startswith("sz.3")):
            tickers.append(code)

    if not tickers:
        # Fallback: read from PG
        logger.info("BaoStock query_all_stock returned 0, using PG stock list")
        pool = _get_pg_pool()
        if pool:
            conn = pool.getconn()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT DISTINCT ticker FROM data_history WHERE data_type='kline_daily' ORDER BY ticker")
                    for row in cur.fetchall():
                        t = row[0]
                        bs_ticker = f"sh.{t}" if t.startswith("6") else f"sz.{t}"
                        tickers.append(bs_ticker)
            finally:
                pool.putconn(conn)
    return tickers


def load_progress(interval: str) -> dict:
    f = _progress_file(interval)
    if not f.exists():
        return {"completed": [], "total_bars": 0}
    try:
        return json.loads(f.read_text())
    except Exception:
        return {"completed": [], "total_bars": 0}


def save_progress(interval: str, state: dict) -> None:
    """Persist the run state for an interval ("30" -> bs_30min_state.json)."""
    _write_progress_file(_progress_file(interval), state)


def save_named_progress(name: str, state: dict) -> None:
    """Write ``bs_<name>_state.json`` verbatim.

    Unlike save_progress this does not route through the ``<interval>min``
    naming helper, so callers can persist auxiliary baselines such as
    ``30min_full`` / ``30min_shallow`` without "min" being appended twice.
    """
    _write_progress_file(PROGRESS_DIR / f"bs_{name}_state.json", state)


def _write_progress_file(f: Path, state: dict) -> None:
    PROGRESS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(state, indent=2))
        tmp.replace(f)
    except PermissionError:
        try:
            import shutil
            shutil.copy2(str(tmp), str(f))
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def bs_code_to_ticker(bs_code: str) -> str:
    """Convert BaoStock code (sh.600519) to plain ticker (600519)."""
    return bs_code.split(".")[1]


# ── Proxy-safe connection layer ──────────────────────────────────────────────

def resolve_baostock_ip() -> str:
    """Resolve the real BaoStock IP via DNS-over-HTTPS.

    The proxy TUN returns a fake IP (198.18.0.x) for every domain via plain
    DNS, which blackholes the TCP session. DoH responses over HTTPS survive.
    """
    import json as _json
    import urllib.request
    for server in ("223.5.5.5", "1.12.12.12"):
        try:
            url = f"https://{server}/resolve?name={BAOSTOCK_HOST}&type=A"
            req = urllib.request.Request(url, headers={"Accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                answers = _json.loads(r.read()).get("Answer", [])
            ips = [a["data"] for a in answers if a.get("type") == 1]
            if ips:
                return ips[0]
        except Exception as exc:
            logger.warning("DoH resolve via %s failed: %r", server, exc)
    return BAOSTOCK_FALLBACK_IP


class _BaostockSocketGuard:
    """Wraps the baostock socket so EOF raises instead of letting
    send_msg() busy-loop forever on empty recv (the freeze mechanism).

    Also forces an explicit socket timeout: baostock creates sockets without
    one, and a timeoutless recv blocks forever even inside our deadline
    loop (the deadline check only runs between recv calls)."""

    RECV_TIMEOUT = 30  # seconds per recv chunk — fail fast on dead connections (was 15s; bumped for flaky BaoStock link)

    def __init__(self, sock):
        self._sock = sock

    def _recv_bounded(self, bufsize):
        """recv with a hard, interruptible deadline via select.select.

        Windows socket.settimeout() proved unreliable for the
        'connect succeeds but stream never fills' case — select.select
        enforces a true wall.
        """
        import select as _select
        sock = self._sock
        rlist, _, _ = _select.select([sock], [], [], self.RECV_TIMEOUT)
        if not rlist:
            raise TimeoutError(f"recv exceeded {self.RECV_TIMEOUT}s")
        return sock.recv(bufsize)

    def send(self, data):
        return self._sock.send(data)

    def recv(self, bufsize):
        chunk = self._recv_bounded(bufsize)
        if not chunk:
            raise ConnectionError("BaoStock closed the connection (EOF)")
        return chunk

    def close(self):
        return self._sock.close()

    def __getattr__(self, name):
        return getattr(self._sock, name)


# Receive bounds for one baostock message (a full page of rows is ~1MB)
_BS_MAX_RECV = 64 * 1024 * 1024
_BS_MSG_DEADLINE = 60  # seconds per request/response cycle
# Hard wall per stock.  Measured per-stock 5min fetch spans: p50=106s, p90=160s,
# p95=294s.  The old 180s wall killed ~7% of *healthy* fetches (p95>180), and
# because the abandoned worker still owned the shared socket it also corrupted
# the NEXT stock's reads (every one of 1,160 UnicodeDecodeError events followed
# a different stock's timeout).  600s covers >97% of real work; anything still
# running at 600s is genuinely wedged and is handled by the stuck-guard below.
_BS_STOCK_TIMEOUT = 600  # hard wall per stock (10min)

# Seconds to wait for an abandoned fetch worker to release the socket lock after
# we force-close its socket.  The worker can be mid-`time.sleep()` in a year
# retry (max ~40s), so this must comfortably exceed that.
_BS_TIMEOUT_GRACE = 120

# Serialises socket ownership between the main loop and a possibly-abandoned
# fetch worker.  A timed-out worker keeps using the *shared* baostock socket;
# if the main loop reconnects and issues a request on a new socket while the
# zombie is still recv-ing, the two response streams interleave and decode as
# garbage.  Holding this lock for the whole fetch means the main loop cannot
# touch the socket until the zombie is provably gone.
_BS_FETCH_LOCK = threading.Lock()

_TIMEOUT_SENTINEL = object()  # module-level singleton for _run_with_timeout


class BaoStockStuck(RuntimeError):
    """An abandoned fetch worker would not release the shared socket.

    Reusing the socket is unsafe (cross-thread corruption), so the only correct
    recovery is to exit the process cleanly and let the supervisor start a
    fresh one with no zombie threads.
    """


def _force_close_socket() -> None:
    """Best-effort close of the shared baostock socket to unblock a zombie recv.

    Closing makes the abandoned worker's next recv() raise immediately, so it
    unwinds and releases _BS_FETCH_LOCK.  Safe here because the main loop has
    not reconnected yet (import_stock_bs only reconnects after we return).
    """
    try:
        import baostock.common.context as _ctx
        sock = getattr(_ctx, "default_socket", None)
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass
    except Exception:
        pass


def _install_patched_send_msg() -> None:
    """Replace baostock's send_msg with a hardened version.

    The original swallows every exception (returns None) and loops on recv
    forever — no size cap, no deadline — which combined with a proxy-mangled
    connection produces silent infinite busy-loops. This version raises so
    callers (and our retry logic) can see failures, and bounds every cycle.
    """
    import baostock.util.socketutil as sockutil
    import baostock.common.contants as cons
    import baostock.common.context as bctx
    import zlib

    if getattr(sockutil, "_ta_patched", False):
        return

    def _send_msg(msg):
        if not hasattr(bctx, "default_socket"):
            raise ConnectionError("BaoStock socket not initialized (not logged in)")
        sock_ = getattr(bctx, "default_socket")
        msg = msg + "\n"
        sock_.send(bytes(msg, encoding="utf-8"))
        receive = b""
        deadline = time.monotonic() + _BS_MSG_DEADLINE
        while True:
            try:
                chunk = sock_.recv(8192)
            except (TimeoutError, ConnectionError, OSError):
                raise  # _BaostockSocketGuard / _recv_bounded already classified these
            receive += chunk
            if len(receive) > _BS_MAX_RECV:
                raise ConnectionError(f"BaoStock response exceeds {_BS_MAX_RECV} bytes")
            if time.monotonic() > deadline:
                raise TimeoutError(f"BaoStock response not complete within {_BS_MSG_DEADLINE}s")
            if receive[-13:] == b"<![CDATA[]]>\n":
                break
        head_str = bytes.decode(receive[0:cons.MESSAGE_HEADER_LENGTH])
        head_arr = head_str.split(cons.MESSAGE_SPLIT)
        if head_arr[1] in cons.COMPRESSED_MESSAGE_TYPE_TUPLE:
            head_inner_length = int(head_arr[2])
            try:
                decompressed = zlib.decompress(
                    receive[cons.MESSAGE_HEADER_LENGTH:cons.MESSAGE_HEADER_LENGTH + head_inner_length]
                )
            except zlib.error as exc:
                raise ConnectionError(f"BaoStock gzip decompress failed: {exc}") from exc
            try:
                body_str = bytes.decode(decompressed)
            except UnicodeDecodeError as exc:
                raise ConnectionError(f"BaoStock body decode failed: {exc}") from exc
            return head_str + body_str
        try:
            return bytes.decode(receive)
        except UnicodeDecodeError as exc:
            raise ConnectionError(f"BaoStock response decode failed: {exc}") from exc

    sockutil.send_msg = _send_msg
    sockutil._ta_patched = True


def _apply_socket_guard() -> None:
    import baostock.common.context as _ctx
    sock = getattr(_ctx, "default_socket", None)
    if sock is not None and not isinstance(sock, _BaostockSocketGuard):
        _ctx.default_socket = _BaostockSocketGuard(sock)


def _bs_login_guarded(timeout: float = 60) -> "object":
    """Call bs.login() with a hard time wall.

    baostock's login() creates a raw socket via get_default_socket() that
    inherits no timeout and isn't guarded by _BaostockSocketGuard until
    *after* login succeeds — so a frozen login blocks forever. We run it
    in a worker thread and abandon it past ``timeout``.
    """
    import baostock as bs
    import threading

    box: dict = {}

    def _worker():
        try:
            box["result"] = bs.login()
        except Exception as exc:
            box["error"] = exc

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"BaoStock login exceeded {timeout}s")
    if "error" in box:
        raise box["error"]
    return box.get("result")


def bs_login() -> bool:
    """Login to BaoStock through the proxy-safe path (real IP + guards)."""
    import baostock.common.contants as _contants

    _install_patched_send_msg()

    # Throttle logins.  A healthy run should log in once and then fetch thousands
    # of stocks; a burst of logins is the signature that got our IP rate-limited.
    global _last_login_ts
    _wait = LOGIN_MIN_INTERVAL - (time.time() - _last_login_ts)
    if _wait > 0:
        time.sleep(_wait)
    _last_login_ts = time.time()

    real_ip = resolve_baostock_ip()
    _contants.BAOSTOCK_SERVER_IP = real_ip
    logger.info("BaoStock server: %s -> %s", BAOSTOCK_HOST, real_ip)

    try:
        lg = _bs_login_guarded(timeout=60)
    except Exception as exc:
        logger.error("BaoStock login failed: %r", exc)
        return False
    if lg.error_code != '0':
        logger.error("BaoStock login failed: %s", lg.error_msg)
        return False
    _apply_socket_guard()
    return True


def _cleanup_baostock_session() -> None:
    """Force-clean a stale baostock session before reconnecting.

    A timed-out worker thread leaves default_socket open + a stale user_id in
    context — subsequent login() either reuses the dead socket or errors with
    "用户未登录". Tear everything down cleanly.
    """
    import baostock as bs
    import baostock.common.context as _ctx
    try:
        bs.logout()
    except Exception:
        pass
    # Clear the stale socket/user_id so next login creates a fresh one
    for attr in ("default_socket", "user_id"):
        if hasattr(_ctx, attr):
            try:
                delattr(_ctx, attr)
            except Exception:
                setattr(_ctx, attr, None)
    # Best-effort force-close the old socket
    sock = getattr(_ctx, "default_socket", None)
    if sock is not None:
        try:
            sock.close()
        except Exception:
            pass


def bs_reconnect(max_attempts: int = 5) -> bool:
    """Force-reconnect the BaoStock session. Returns True on success."""
    import baostock as bs

    for attempt in range(1, max_attempts + 1):
        _cleanup_baostock_session()
        try:
            lg = bs_login()
        except Exception as exc:
            logger.warning("BaoStock reconnect attempt %d failed: %r", attempt, exc)
            time.sleep(5 * attempt)
            continue
        if lg:
            logger.info("BaoStock reconnected (attempt %d)", attempt)
            return True
        logger.warning("BaoStock reconnect attempt %d failed: login refused", attempt)
        time.sleep(5 * attempt)
    return False


def rebuild_state_from_pg(interval: str, min_days: int = 100) -> dict:
    """Rebuild progress state from PG ground truth.

    A stock counts as completed only if it has >= min_days of daily bar-batches
    in data_history. Protects against state files corrupted by connection-death
    runs that marked stocks complete with 0 bars.
    """
    data_type, param_hash, _, _, _ = INTERVAL_MAP[interval]
    pool = _get_pg_pool()
    if pool is None:
        raise RuntimeError("PostgreSQL not available")
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT ticker, COUNT(*) FROM data_history
                   WHERE data_type = %s AND param_hash = %s
                   GROUP BY ticker HAVING COUNT(*) >= %s""",
                (data_type, param_hash, min_days),
            )
            tickers = {row[0] for row in cur.fetchall()}
    finally:
        pool.putconn(conn)

    bs_codes = sorted(f"sh.{t}" if t.startswith("6") else f"sz.{t}" for t in tickers)
    return {"completed": bs_codes, "total_bars": 0}


def coverage_from_pg(interval: str) -> dict:
    """Classify every ticker by the year-span of history actually stored in PG.

    Row counts lie: a stock whose 2021-2022 fetches never landed still has
    thousands of rows from the other years, so ``>= min_days`` marks it complete
    even though a chunk of its history is missing. What matters is where the
    data starts, whether the years present form an unbroken run, and whether
    that run reaches the current year.

    "Where it starts" cannot be judged against a fixed year: a stock listed in
    2023 has no 2020 bars and must not be re-crawled forever. ``kline_daily``
    spans 2014+ and is the reference for each ticker's true first year — a
    minute series is only expected from max(that year, MINUTE_HISTORY_START).

    Returns {"full": [bs_codes], "shallow": [bs_codes],
             "gaps": {code: (first, last, years, expected_first)}}.
    """
    data_type, param_hash, _, _, _ = INTERVAL_MAP[interval]
    pool = _get_pg_pool()
    if pool is None:
        raise RuntimeError("PostgreSQL not available")
    current_year = int(END_DATE[:4])
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            # Listing-year reference: kline_daily reaches back to 2014, so its
            # first year per ticker approximates when the stock started trading.
            cur.execute(
                """SELECT ticker, min(extract(year from trade_date))::int
                   FROM data_history
                   WHERE data_type = 'kline_daily'
                   GROUP BY ticker"""
            )
            ref_first = {t: y for t, y in cur.fetchall()}
            cur.execute(
                """SELECT ticker,
                          min(extract(year from trade_date))::int,
                          max(extract(year from trade_date))::int,
                          count(DISTINCT extract(year from trade_date))::int
                   FROM data_history
                   WHERE data_type = %s AND param_hash = %s
                   GROUP BY ticker""",
                (data_type, param_hash),
            )
            rows = cur.fetchall()
    finally:
        pool.putconn(conn)

    def to_bs(t: str) -> str:
        return f"sh.{t}" if t.startswith("6") else f"sz.{t}"

    full, shallow, gaps = [], [], {}
    for ticker, first_year, last_year, n_years in rows:
        code = to_bs(ticker)
        expected_first = max(ref_first.get(ticker, MINUTE_HISTORY_START), MINUTE_HISTORY_START)
        complete = (
            n_years == last_year - first_year + 1
            and last_year >= current_year
            and first_year <= expected_first
        )
        if complete:
            full.append(code)
        else:
            shallow.append(code)
            gaps[code] = (first_year, last_year, n_years, expected_first)
    return {"full": sorted(full), "shallow": sorted(shallow), "gaps": gaps}


def _listing_year_span(tickers: list[str] | None = None) -> dict[str, tuple[int, int]]:
    """First/last year with daily bars per ticker, from PG ground truth.

    kline_daily reaches back to 2014, so its first year per ticker
    approximates the listing year (and its last year the delisting year for
    departed stocks).  Years outside this span cannot contain minute bars, so
    the importer skips them without a query — a throttled query on a
    guaranteed-empty year is indistinguishable from a real failure and used to
    keep stocks stuck in "failed" forever.  Tickers absent from kline_daily
    get no entry; callers treat that as "no knowledge, skip nothing".

    ``tickers`` (optional) restricts the query to those bare codes — the full
    GROUP BY over data_history takes minutes, the filtered one seconds.
    """
    pool = _get_pg_pool()
    if pool is None:
        return {}
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            if tickers:
                cur.execute(
                    """SELECT ticker,
                              min(extract(year from trade_date))::int,
                              max(extract(year from trade_date))::int
                       FROM data_history
                       WHERE data_type = 'kline_daily' AND ticker = ANY(%s)
                       GROUP BY ticker""",
                    (tickers,),
                )
            else:
                cur.execute(
                    """SELECT ticker,
                              min(extract(year from trade_date))::int,
                              max(extract(year from trade_date))::int
                       FROM data_history
                       WHERE data_type = 'kline_daily'
                       GROUP BY ticker"""
                )
            return {t: (y0, y1) for t, y0, y1 in cur.fetchall()}
    finally:
        pool.putconn(conn)


def _fetch_bars_chunked(
    bs_code: str,
    freq: str,
    sink: list | None = None,
    years_out: list[int] | None = None,
    skip_years: set[int] | frozenset[int] | None = None,
) -> tuple[list[dict], bool]:
    """Fetch all bars for one stock, querying year-by-year.

    BaoStock's deep pagination is pathologically slow (~8 pages for a 6-year
    5min range = 190s); year chunks stay within 1-2 pages each (~16s total).

    ``sink`` (optional) is a caller-owned list.  When supplied, completed years
    are appended to it *as they finish*, so if this call is abandoned on a
    timeout the caller still has every year fetched so far and can persist them
    instead of discarding hours of work (the old code threw away ~37M bars).

    ``years_out`` (optional) receives every year whose fetch fully succeeded
    (query + pagination + post-read health check all clean), so the caller can
    record per-year progress and skip those years on the next pass.  A year
    whose pagination broke mid-stream is NOT reported here.

    ``skip_years`` (optional) years already recorded done — fetched cleanly in
    an earlier pass and persisted to PG.  Skipped without a query, so a re-pass
    over a half-completed stock only pays for its missing years instead of
    re-downloading all of them every pass (the throttle amplifier this removes).

    Returns (bars, partial):
      - bars: collected bars (may be partial if some years failed)
      - partial: True if any year failed (data is incomplete, needs retry)
    """
    import baostock as bs

    bars: list[dict] = sink if sink is not None else []
    partial = False
    start_year = int(START_DATE[:4])
    end_year = int(END_DATE[:4])
    for year in range(start_year, end_year + 1):
        if skip_years and year in skip_years:
            continue
        sd = START_DATE if year == start_year else f"{year}-01-01"
        ed = END_DATE if year == end_year else f"{year}-12-31"

        # Retry the year-chunk per BaoStock's intermittent throttling.
        # 2 attempts, not 4: each attempt burns a recv wall while the server is
        # slow, and with per-year resume the year is cheaply retried next pass —
        # 4 walls per year turned every throttled stock into ~8 min of pure
        # waiting (the dominant cost of a pass, 2026-10-31 afternoon).
        rs = None
        for _yr_attempt in range(2):
            try:
                rs = bs.query_history_k_data_plus(
                    bs_code,
                    "date,open,high,low,close,volume,amount",
                    start_date=sd,
                    end_date=ed,
                    frequency=freq,
                    adjustflag="3",
                )
                if rs.error_code == '0':
                    break
                logger.warning("BaoStock %s %s %s~%s error: %s (attempt %d/2)",
                               bs_code, freq, sd, ed, rs.error_msg, _yr_attempt + 1)
            except (TimeoutError, ConnectionError, OSError) as exc:
                logger.warning("BaoStock %s %s %s~%s recv fail: %r (attempt %d/2)",
                               bs_code, freq, sd, ed, exc, _yr_attempt + 1)
                rs = None
            time.sleep(10 * (_yr_attempt + 1))
        if rs is None or rs.error_code != '0':
            # This year failed — keep bars collected so far, mark as partial
            logger.warning("BaoStock year %d failed for %s %s after 2 attempts (keeping %d bars so far)",
                           year, bs_code, freq, len(bars))
            partial = True
            break

        year_bars = 0
        while rs.error_code == '0' and rs.next():
            row = rs.get_row_data()
            try:
                date_str = row[0]  # "2023-09-01"
                o = float(row[1]) if row[1] else 0
                h = float(row[2]) if row[2] else 0
                l = float(row[3]) if row[3] else 0
                c = float(row[4]) if row[4] else 0
                v = int(float(row[5])) if row[5] else 0
                a = float(row[6]) if len(row) > 6 and row[6] else 0
                if o == 0 and c == 0:
                    continue  # skip empty rows
                bars.append({"date": date_str, "open": o, "high": h, "low": l, "close": c, "volume": v, "amount": a})
                year_bars += 1
            except (ValueError, IndexError):
                continue
        logger.info("BaoStock %s %s %s~%s: %d bars", bs_code, freq, sd, ed, year_bars)
        # After finishing the year-chunk, verify the connection is still healthy
        if rs.error_code != '0':
            logger.warning("BaoStock query broke for %s %s: %s (keeping %d bars so far)",
                           bs_code, freq, rs.error_msg, len(bars))
            partial = True
            break
        if years_out is not None:
            years_out.append(year)
    if not bars:
        # Must propagate `partial`: an empty first-year can be either a
        # genuinely dataless stock (partial=False) or a throttled fetch whose
        # first year failed (partial=True, set above).  Hardcoding False here
        # reported throttled stocks as "empty", so the caller marked them
        # COMPLETE — the deep backfill never ran for them and the pacing/
        # circuit-breaker logic never saw the degradation.
        return [], partial
    # BaoStock's minute `date` field is date-only; stamp HH:MM:SS from the
    # session grid so intra-day bars keep distinct timestamps everywhere downstream
    from .utils import resolve_dateonly_bars as _resolve
    bars, _ = _resolve(bars, f"kline_{freq}min")
    return bars, partial


# Backwards-compat alias (callers built their own object())


def _run_with_timeout(func, arg, timeout: float) -> object:
    """Run a blocking BaoStock call in a worker thread with a hard wall.

    A timeout does NOT let us walk away: the worker still owns the *shared*
    baostock socket.  Historically we abandoned it, the main loop reconnected
    and issued the next stock's query on a new socket, and the zombie's
    interleaved recv() corrupted the response stream (1,160 decode errors, each
    immediately after a different stock timed out).  So on timeout we now:
      1. force-close the socket so the zombie's recv() raises at once,
      2. wait up to _BS_TIMEOUT_GRACE for the worker to unwind and release
         _BS_FETCH_LOCK,
      3. raise BaoStockStuck if it still won't — the caller exits cleanly and
         the supervisor restarts a process with no zombie threads.
    """
    box: dict = {}
    done = threading.Event()

    def _worker():
        try:
            box["result"] = func(arg)
        except BaseException as exc:
            box["error"] = exc
        finally:
            done.set()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    if done.wait(timeout):
        if "error" in box:
            raise box["error"]
        return box.get("result")

    # Timed out: the worker is still alive and may still be using the socket.
    logger.warning("BaoStock fetch exceeded %ss — force-closing socket to unblock worker", timeout)
    _force_close_socket()
    if not done.wait(_BS_TIMEOUT_GRACE):
        raise BaoStockStuck(
            f"fetch worker still alive {_BS_TIMEOUT_GRACE}s after socket close; "
            "cannot safely reuse the shared socket"
        )
    # Worker has unwound and released the socket; the session is dead but no
    # zombie is left behind, so the caller can reconnect safely.
    logger.warning("Abandoned fetch worker exited; reconnecting with a clean socket")
    return _TIMEOUT_SENTINEL


# Backwards-compat alias (callers built their own object())


def _write_bars_pg(ticker: str, data_type: str, param_hash: str, bars: list[dict], pool) -> tuple[bool, int]:
    """Persist bars to data_history (idempotent upsert). Returns (written, bars_count).

    Never raises: a PG failure returns (False, 0) so the caller can classify the
    stock as failed rather than silently marking it complete with no rows.
    """
    by_date: dict[str, list[dict]] = {}
    for bar in bars:
        td = bar["date"][:10]
        by_date.setdefault(td, []).append(bar)

    conn = pool.getconn()
    written = False
    try:
        with conn.cursor() as cur:
            from psycopg2.extras import execute_values
            rows = [
                (ticker, data_type, td, param_hash,
                 json.dumps(day_bars, ensure_ascii=False), time.time())
                for td, day_bars in sorted(by_date.items())
            ]
            execute_values(
                cur,
                """INSERT INTO data_history (ticker, data_type, trade_date, param_hash, result, updated_at)
                   VALUES %s
                   ON CONFLICT (ticker, data_type, trade_date, param_hash) DO UPDATE SET
                     result = EXCLUDED.result,
                     updated_at = EXCLUDED.updated_at""",
                rows,
                template="(%s, %s, %s, %s, %s, to_timestamp(%s))",
                page_size=200,
            )
        conn.commit()
        written = True
    except Exception as exc:
        conn.rollback()
        logger.error("PG write failed %s/%s: %s", ticker, data_type, exc)
    finally:
        pool.putconn(conn)
    return written, len(bars)


def import_stock_bs(
    bs_code: str,
    freq: str,
    pool,
    bs_session,
    skip_years: set[int] | None = None,
) -> tuple[str, int, list[int]]:
    """Import one stock for one frequency from BaoStock.

    Returns (status, bars_count, years_ok) where status is:
      - "ok":      data fetched and written to PG (complete)
      - "partial": some years fetched and written, but incomplete — caller should retry
      - "empty":   query succeeded but stock has no minute data (legitimately)
      - "failed":  connection/query error — caller must NOT mark as complete
    ``years_ok`` lists the years whose fetch fully succeeded this call.  On
    "ok"/"partial"/"empty" those years' data is persisted (or legitimately
    absent); on "failed" nothing was persisted, so the caller must not record
    them.
    """
    import baostock as bs

    data_type, param_hash, _, _, bs_name = INTERVAL_MAP[freq]
    ticker = bs_code_to_ticker(bs_code)

    # Shared with the worker: completed years land here as they finish, so a
    # timeout can still persist them instead of discarding the whole stock.
    # ``years_out`` parallels sink with the year numbers, for per-year resume.
    sink: list[dict] = []
    years_out: list[int] = []

    # Hold the fetch lock for the whole socket-bound section.  If a previous
    # stock timed out, its worker may still be draining the shared socket; we
    # must not issue this stock's query until that worker is gone.
    if not _BS_FETCH_LOCK.acquire(timeout=_BS_STOCK_TIMEOUT + _BS_TIMEOUT_GRACE):
        raise BaoStockStuck("could not acquire fetch lock — a previous worker never released the socket")
    timed_out = False
    try:
        result = _run_with_timeout(
            lambda _: _fetch_bars_chunked(bs_code, freq, sink, years_out, skip_years),
            None, _BS_STOCK_TIMEOUT,
        )
        if result is _TIMEOUT_SENTINEL:
            timed_out = True
            bars, partial = [], True
            logger.warning("BaoStock fetch timeout (> %ds) for %s %s — salvaging %d bars from completed years",
                           _BS_STOCK_TIMEOUT, bs_code, freq, len(sink))
        else:
            bars, partial = result  # type: ignore[misc]
    except BaoStockStuck:
        raise
    except Exception as exc:
        logger.warning("BaoStock exception %s/%s: %r", ticker, freq, exc)
        # Salvage completed years exactly like the timeout path: a generic
        # exception (decode error, connection reset) can fire AFTER several
        # years finished parsing — discarding the sink threw away good bars
        # and kept such stocks "failed" forever (observed on the 26-stock
        # residue, 2026-11-10: sz.001228 fetched 2022+2023 then lost them).
        if sink:
            try:
                from .utils import resolve_dateonly_bars as _resolve
                salvaged, _ = _resolve(list(sink), f"kline_{freq}min")
                written, n = _write_bars_pg(ticker, data_type, param_hash, salvaged, pool)
                if written:
                    logger.info("%s/%s: salvaged %d bars from exception (partial)", ticker, freq, n)
                    return "partial", n, years_out
            except Exception:
                logger.warning("%s/%s: salvage-after-exception also failed", ticker, freq)
        return "failed", 0, years_out
    finally:
        _BS_FETCH_LOCK.release()

    if timed_out:
        # Persist whatever years finished before the wall, then let the caller
        # retry the remainder.  Date-only bars need the session grid applied
        # (the worker never reached its own _resolve step).
        if sink:
            from .utils import resolve_dateonly_bars as _resolve
            salvaged, _ = _resolve(list(sink), f"kline_{freq}min")
            written, n = _write_bars_pg(ticker, data_type, param_hash, salvaged, pool)
            if written:
                logger.info("%s/%s: salvaged %d bars from timed-out fetch (partial)", ticker, freq, n)
                return "partial", n, years_out
        return "failed", 0, years_out

    if not bars:
        # 0 bars is ambiguous: a genuinely empty stock (every year query
        # succeeded, no minute data) or a throttled fetch whose first year
        # already failed (partial=True, bars=[]).  Collapsing both into "empty"
        # made the caller mark throttled stocks as COMPLETE with no/partial
        # data, so they were never retried — silently permanent data gaps.
        #
        # partial + no bars means the FIRST query already failed, i.e. the
        # shared session socket is dead.  Report "failed" (not "partial"): the
        # caller only reconnects on "failed", so classifying a dead socket as
        # "partial" made every following stock reuse the same dead connection
        # until a deep backoff that never repaired it — the run sat idle for
        # hours while a fresh login worked instantly.
        return ("failed", 0, years_out) if partial else ("empty", 0, years_out)

    written, bars_count = _write_bars_pg(ticker, data_type, param_hash, bars, pool)

    # Critical: a PG write failure must NOT be reported as success — otherwise the
    # stock is marked complete with zero rows persisted (silent data loss).
    if not written:
        return "failed", 0, years_out
    if partial:
        logger.info("%s/%s: PARTIAL — %d bars saved, needs retry for remaining years",
                     ticker, freq, bars_count)
        return "partial", bars_count, years_out
    return "ok", bars_count, years_out


def main():
    parser = argparse.ArgumentParser(description="BaoStock minute-data importer")
    parser.add_argument("--intervals", type=str, default="5,15,30,60",
                        help="Comma-separated frequencies (5,15,30,60)")
    parser.add_argument("--tickers", type=str, default=None, help="Comma-separated bs_codes (sh.600519)")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--rebuild", action="store_true",
                        help="Rebuild progress state from PG ground truth (repairs corrupted state files)")
    parser.add_argument("--min-days", type=int, default=100,
                        help="Min PG day-rows for a stock to count as complete during --rebuild "
                             "(use 800 to force re-import of partial data)")
    parser.add_argument("--coverage", action="store_true",
                        help="Report how many years of history each stock actually has in PG "
                             "(year-contiguity, not just row count) and write two state "
                             "baselines: '_full' = skip these, '_shallow' = re-import these")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        handlers=log_handlers("baostock_import.log"),
    )

    intervals = [i.strip() for i in args.intervals.split(",") if i.strip() in INTERVAL_MAP]
    if not intervals:
        logger.error("No valid intervals. Supported: %s", list(INTERVAL_MAP.keys()))
        sys.exit(1)

    pool = _get_pg_pool()
    if pool is None:
        logger.error("PostgreSQL not available")
        sys.exit(1)

    if args.status:
        for iv in intervals:
            state = load_progress(iv)
            c = len(state.get("completed", []))
            logger.info("%smin: %d stocks, %d bars", iv, c, state.get("total_bars", 0))
        return

    if args.coverage:
        # Baseline a run without guessing: stocks with an unbroken year span are
        # already in PG and must not be re-fetched (a full 30min re-crawl is ~65h
        # of BaoStock calls for data we already have); stocks with holes go last.
        for iv in intervals:
            cov = coverage_from_pg(iv)
            total = len(cov["full"]) + len(cov["shallow"])
            logger.info(
                "%smin: %d/%d stocks have an unbroken year span in PG; %d have gaps",
                iv, len(cov["full"]), total, len(cov["shallow"]),
            )
            for code, (fy, ly, ny) in sorted(cov["gaps"].items())[:10]:
                logger.info("  gap %s: years %d-%d but only %d present", code, fy, ly, ny)
            if cov["gaps"]:
                logger.info("  (+%d more)", max(0, len(cov["gaps"]) - 10))
            save_named_progress(f"{iv}min_full", {"completed": cov["full"], "total_bars": 0})
            save_named_progress(f"{iv}min_shallow", {"completed": cov["shallow"], "total_bars": 0})
            logger.info(
                "  wrote baselines: bs_%smin_full_state.json (%d) / bs_%smin_shallow_state.json (%d)",
                iv, len(cov["full"]), iv, len(cov["shallow"]),
            )
        return

    if args.rebuild:
        for iv in intervals:
            state = rebuild_state_from_pg(iv, min_days=args.min_days)
            save_progress(iv, state)
            logger.info("%smin: rebuilt from PG — %d stocks verified complete", iv, len(state["completed"]))
        return

    if args.reset:
        for iv in intervals:
            save_progress(iv, {"completed": [], "total_bars": 0})
        logger.info("Progress reset")
        return

    # Two importers would share the same progress files and double BaoStock's
    # request rate, which is what extended the IP ban. The admin commands above
    # return before this point so they stay usable while an import is running.
    # The lock is released by its atexit hook on every exit path.
    try:
        InstanceLock("baostock_importer").acquire()
    except AlreadyRunning as exc:
        logger.error("%s — refusing to start a second importer", exc)
        sys.exit(1)

    if not bs_reconnect():
        # Initial login could not get through.  Treat this as an upstream outage
        # (e.g. BaoStock blocking our IP for a while), not a crash: back off and
        # exit 0 so the supervisor defers its retry rather than hot-restarting
        # and burning its hourly cap in minutes.
        logger.error("BaoStock unavailable at startup — backing off %d minutes.",
                     INITIAL_LOGIN_BACKOFF // 60)
        time.sleep(INITIAL_LOGIN_BACKOFF)
        sys.exit(0)

    # Register emergency progress save on SIGTERM/SIGINT so forced kills (taskkill)
    # don't lose the state accumulated during the current interval loop.
    _emergency_state = {"freq": None, "state": None}

    def _save_on_signal(signum: int, _frame):
        logger.warning("Received signal %d — saving emergency progress before exit", signum)
        if freq_obj := _emergency_state["freq"]:
            if st := _emergency_state["state"]:
                try:
                    save_progress(freq_obj, st)
                except Exception as e:
                    logger.error("Emergency save failed: %s", e)
        sys.exit(2)

    signal.signal(signal.SIGTERM, _save_on_signal)
    signal.signal(signal.SIGINT, _save_on_signal)
    atexit.register(lambda: _save_on_signal(0, None) if _emergency_state["freq"] else None)

    # Mark start time per interval so slow runs can log wall-clock
    _batch_start = time.time()

    # Get ticker list (needs bs session active)
    if args.tickers:
        tickers = [t.strip() for t in args.tickers.split(",")]
    else:
        logger.info("Fetching all A-share tickers...")
        for _fetch_attempt in range(4):
            try:
                tickers = get_all_tickers_bs()
            except Exception as exc:
                logger.warning("get_all_tickers attempt %d failed: %r", _fetch_attempt + 1, exc)
                if not bs_reconnect():
                    logger.error("BaoStock unreachable; aborting ticker fetch")
                    bs.logout(); sys.exit(1)
                continue
            if tickers:
                break
            logger.warning("get_all_tickers returned empty (attempt %d); retrying", _fetch_attempt + 1)
            time.sleep(5 * (_fetch_attempt + 1))
        if not tickers:
            logger.error("No tickers obtained from BaoStock; aborting")
            bs.logout()
            sys.exit(1)
        logger.info(f"Found {len(tickers)} tickers")

    if not tickers:
        bs.logout()
        sys.exit(1)

    # A previous run may have already finished this exact interval set.
    try:
        if _completion_marker().read_text().strip() == ",".join(intervals):
            logger.info("Import already complete for intervals %s — nothing to do.",
                        ",".join(intervals))
            bs.logout()
            return
    except OSError:
        pass

    for freq in intervals:
        data_type, param_hash, td_stable, td_prefix, bs_name = INTERVAL_MAP[freq]
        logger.info(f"\n{'='*60}\nBaoStock {bs_name} import ({data_type})\n{'='*60}")

        state = load_progress(freq)
        _emergency_state["freq"] = freq
        _emergency_state["state"] = state
        # Per-year resume: years fetched cleanly in earlier passes are skipped
        # forever, so a half-completed stock re-pays only its missing years
        # instead of re-downloading all of them every pass (each pass previously
        # restarted from the stock's first year, so a throttled server turned
        # the 917-stock backlog into weeks of re-pulled duplicate requests).
        years_done = state.setdefault("years_done", {})
        completed = set(state.get("completed", []))
        # A graduated stock must not linger on the failed list.  The graduation
        # branch used to append to "completed" without removing from "failed",
        # so 210 stocks sat in BOTH lists and were re-queued (and re-pulled in
        # full) every single pass while "Remaining: 917" never moved.
        # Ground truth: a stock in "completed" is done.
        stale = completed & set(state.get("failed", []))
        if stale:
            logger.info("Purging %d graduated stock(s) lingering on the failed list", len(stale))
            state["failed"] = sorted(set(state.get("failed", [])) - stale)
        # Previously-failed stocks go last: don't let server-throttled
        # stragglers block broad progress across the other 5,000 stocks.
        failed_prev = set(state.get("failed", []))
        remaining = [t for t in tickers if t not in completed and t not in failed_prev]
        remaining += sorted(failed_prev & set(tickers))
        logger.info(f"Already: {len(completed)}, Failed(skipped): {len(failed_prev)}, Remaining: {len(remaining)}")

        total_bars = state.get("total_bars", 0)
        start_time = time.time()
        last_save = time.time()
        consecutive_failures = 0
        circuit_breaker_open = False  # True when BaoStock is down — stop hammering
        circuit_breaker_until = 0  # Unix timestamp when we can retry
        pacing = PACING_MIN
        rough_streak = 0  # consecutive stocks whose years did not all come back
        deep_backoff_level = 0  # consecutive sustained-throttle pauses (escalates)

        # Listing-aware year pruning (filtered to the queue — the unfiltered
        # GROUP BY takes minutes): years outside the ticker's kline_daily span
        # cannot hold minute bars.
        listing_span = _listing_year_span(
            [bs_code.split(".", 1)[1] for bs_code in remaining]
        ) if remaining else {}
        end_year = int(END_DATE[:4])

        for i, bs_code in enumerate(remaining):
            # Adaptive pacing (AIMD) — see PACING_* above.
            time.sleep(pacing)

            # Fetch, retrying once.  Reconnect ONLY when the fetch actually
            # failed — this used to run after *every* stock unconditionally, so
            # the importer logged out and back in ~once per stock (7,600+ logins
            # overall), which is the request pattern that got our IP
            # rate-limited by BaoStock in the first place.
            status = "failed"
            years_ok: list[int] = []
            skip_years = set(years_done.get(bs_code, ()))
            span = listing_span.get(bs_code.split(".", 1)[1])
            if span:
                # Pre-listing / post-delisting years: guaranteed empty, skip
                # without spending a (throttle-exposed) query on them.
                skip_years |= set(range(MINUTE_HISTORY_START, span[0]))
                skip_years |= set(range(span[1] + 1, end_year + 1))
            if skip_years:
                logger.info("%s %s: skipping %d year(s) (recorded-done or outside listing span): %s",
                            bs_name, bs_code, len(skip_years), sorted(skip_years))
            for attempt in range(1, 3):  # reduced from 3 to 2 — 3rd attempt rarely succeeds for throttled stocks
                try:
                    status, bars, years_ok = import_stock_bs(bs_code, freq, pool, bs, skip_years=skip_years)
                except BaoStockStuck as exc:
                    # A timed-out worker would not release the shared socket.
                    # Reusing it corrupts the next stock's reads, so exit now
                    # and let the supervisor start a clean process.
                    logger.error("BaoStock stuck on %s: %s — exiting for a clean restart", bs_code, exc)
                    save_progress(freq, state)
                    bs.logout()
                    sys.exit(0)
                if status != "failed":
                    break
                logger.warning(
                    "%s %s attempt %d/2 failed — reconnecting", bs_name, bs_code, attempt
                )

            # Per-year progress: record years that were fetched AND persisted.
            # "failed" persists nothing (write-failure/exception paths discard
            # the bars), so its years must not be recorded.
            if status in ("ok", "partial", "empty") and years_ok:
                years_done[bs_code] = sorted(set(years_done.get(bs_code, ())) | set(years_ok))

            if status == "ok":
                rough_streak = 0
                deep_backoff_level = 0  # server is serving again — probe fast next time
                pacing = max(PACING_MIN, pacing * PACING_DECAY)
            elif status == "empty":
                rough_streak = 0  # legitimately no minute data — not degradation
                deep_backoff_level = 0  # the query succeeded, so the server responds
            else:
                # "partial" (some years missing) and "failed" both mean the
                # server is struggling.  Counting partial as healthy was why the
                # circuit breaker never fired during the last throttle: the run
                # ground along at 6 successes / 10 minutes for hours.
                rough_streak += 1
                pacing = min(PACING_MAX, pacing * PACING_GROWTH)
                if pacing >= PACING_MAX and rough_streak >= DEEP_BACKOFF_STREAK:
                    # Escalating probe cadence: each sustained-throttle pause is
                    # twice as long (capped at an hour), so a long penalty window
                    # is probed ever more gently instead of every 10 minutes.
                    deep_backoff_seconds = min(
                        DEEP_BACKOFF_SECONDS * (2 ** deep_backoff_level),
                        DEEP_BACKOFF_MAX,
                    )
                    deep_backoff_level += 1
                    logger.warning(
                        "Sustained throttling (%d stocks degraded in a row) — "
                        "backing off %ds before probing again.",
                        rough_streak, deep_backoff_seconds,
                    )
                    save_progress(freq, state)
                    time.sleep(deep_backoff_seconds)
                    rough_streak = 0
                    # A long sleep never repairs a dead socket.  If the streak
                    # that triggered it was "partial" (not "failed"), the main
                    # loop's reconnect-on-failed branch did not run — the exact
                    # 2026-10-04 stall, where a dead shared socket was reused for
                    # ~50 min.  Force one reconnect so the post-sleep probe is
                    # not sent down a connection we already know is broken.
                    if status != "failed" and not bs_reconnect():
                        logger.warning(
                            "Reconnect after deep backoff failed — continuing to probe.",
                        )
                    # Probe gently: stay at the slow end; AIMD only speeds the
                    # pace back up after the server proves it is serving again.
                    pacing = PACING_MAX

            if status == "failed":
                # The fetch failed — a reconnect may recover a stale session.  If
                # even the reconnect fails, the server itself is down, not this
                # one stock.
                if not bs_reconnect():
                    consecutive_failures += 1
                    save_progress(freq, state)
                    logger.error(
                        "BaoStock reconnect failed for %s (consecutive=%d)",
                        bs_code, consecutive_failures,
                    )
                    # Circuit breaker: after 5 consecutive failures, back off for 10 minutes
                    if consecutive_failures >= 5 and not circuit_breaker_open:
                        circuit_breaker_open = True
                        circuit_breaker_until = time.time() + 600  # 10 minutes
                        logger.error(
                            "Circuit breaker OPEN — BaoStock appears down. Backing off 10 minutes.",
                        )
                    if circuit_breaker_open:
                        if time.time() < circuit_breaker_until:
                            logger.info(
                                "Circuit breaker open, waiting %d seconds...",
                                int(circuit_breaker_until - time.time()),
                            )
                            save_progress(freq, state)
                            bs.logout()
                            sys.exit(0)  # Clean exit — supervisor restarts after delay
                        else:
                            # Cooldown expired, try again
                            circuit_breaker_open = False
                            consecutive_failures = 0
                            logger.info("Circuit breaker CLOSED — retrying BaoStock connection.")
                    time.sleep(30)
                    continue
                time.sleep(8)

                # One stubborn stock must not block the whole run — record and skip
                failed = state.setdefault("failed", [])
                if bs_code not in failed:
                    failed.append(bs_code)
                state["failed"] = sorted(failed)
                consecutive_failures += 1
                logger.error(
                    "Stock %s failed after 2 attempts; skipping (%d failed so far).", bs_code, len(failed),
                )
                # Circuit breaker: after 10 consecutive stock failures, back off
                if consecutive_failures >= 10 and not circuit_breaker_open:
                    circuit_breaker_open = True
                    circuit_breaker_until = time.time() + 300  # 5 minutes
                    logger.error(
                        "Circuit breaker OPEN — too many stock failures. Backing off 5 minutes.",
                    )
                if circuit_breaker_open:
                    if time.time() < circuit_breaker_until:
                        save_progress(freq, state)
                        bs.logout()
                        sys.exit(0)  # Clean exit — supervisor restarts after delay
                    else:
                        circuit_breaker_open = False
                        consecutive_failures = 0
                        logger.info("Circuit breaker CLOSED — retrying.")
                continue

            if status == "partial":
                # Partial data saved to PG; count bars but don't mark complete — needs retry
                consecutive_failures = 0
                total_bars += bars
                failed = state.setdefault("failed", [])
                if bs_code not in failed:
                    failed.append(bs_code)
                state["failed"] = sorted(failed)
                logger.info(
                    "Stock %s partial (%d bars saved); will retry remaining years (%d failed total).",
                    bs_code, bars, len(failed),
                )
            else:  # "ok" / "empty" — graduated
                consecutive_failures = 0
                total_bars += bars
                completed.add(bs_code)
                state["completed"] = sorted(completed)
                # Graduate out of the failed list too, or the stock gets
                # re-queued every pass while the backlog count never shrinks.
                if bs_code in state.get("failed", []):
                    state["failed"] = [f for f in state["failed"] if f != bs_code]
                state["total_bars"] = total_bars

            if time.time() - last_save > 60:
                save_progress(freq, state)
                last_save = time.time()

            if (i + 1) % 50 == 0 or i == 0:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed if elapsed > 0 else 0
                eta = (len(remaining) - i - 1) / rate if rate > 0 else 0
                logger.info(
                    "%s: %d/%d, %d bars (%d failed), pace %.0fs, ETA: %dh %dm",
                    bs_name, i+1, len(remaining), total_bars, len(state.get("failed",[])),
                    pacing, int(eta // 3600), int((eta % 3600) // 60)
                )

            time.sleep(0.02)

        save_progress(freq, state)
        failed = state.get("failed", [])
        if failed:
            logger.info(f"Done! {bs_name}: {total_bars} bars; {len(failed)} stocks FAILED: {failed}")
        else:
            logger.info(f"Done! {bs_name}: {total_bars} bars for {len(tickers)} stocks")

    bs.logout()
    try:
        _completion_marker().write_text(",".join(intervals))
        logger.info("Wrote completion marker for intervals %s", ",".join(intervals))
    except OSError as exc:
        logger.warning("Could not write completion marker: %s", exc)
    logger.info("All intervals complete!")


if __name__ == "__main__":
    main()
