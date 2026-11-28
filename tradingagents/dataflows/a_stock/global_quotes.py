"""港股 / 美股行情快照（push2 clist 全集 + 腾讯批量行情）。

为市场页「港股 / 美股」Tab 提供一次性批量行情 + 内存缓存 + 过滤/排序/分页，
架构与 ``market_quotes.py``（A 股全市场行情列表，Phase 17.32）同款：

    1. 代码全集：push2 ``clist/get``（域名直连失败自动 IP 直连降级，见
       ``stock_fund_flow_rank``），按板块分页拉取（pz=100 为服务端上限），
       磁盘日缓存 ``.global_universe_{market}_{board}.json``（24h）。
    2. 批量行情：腾讯 ``qt.gtimg.cn``——港股 ``r_hk{code}``、美股 ``us{ticker}``，
       800 只/批并发（与 A 股同参）；字段布局实测（2026-11-15）：
       ``[1]名称 [2]代码 [3]最新价 [4]昨收 [5]开盘 [6]成交量 [30]时间 [31]涨跌额
       [32]涨跌% [33]最高 [34]最低 [37]成交额(元) [39]PE [43]振幅 [44]总市值(亿)
       [45]流通市值(亿) [46]英文名``；美股独有 ``[35]币种 [38]换手率``。
       后端归一：成交额**元 → 亿元**（与 A 股行情列表同口径），市值源值已为亿。
       量纲互证：港股腾讯 00700 成交额 12251162809 / 市值 35152.16 亿 与 push2
       ``stock/get`` f48/f20 逐位一致 ✓；美股 AAPL 涨跌幅 0.39% / PE 39.67 /
       市值 51741 亿 与 push2 clist f3/f162/f20 吻合 ✓。
    3. 降级：腾讯批量失败 → 该批行保留全集字段（名称/板块）但行情字段为空，
       排序时缺失值恒排末尾（``filter_sort_page`` 同 ``market_quotes``）。

板块枚举（2026-11-15 push2 实测 count，港股 t 分板来自 ``quote.eastmoney.com``
港股行情页签）：
    hk: ``main``主板(t:3, 2621) / ``gem``创业板(t:4, 310) / ``funds``基金REITs(t:1, 493)
        / ``cbbc``牛熊证(t:5, 5903) / ``warrant``涡轮(t:6, 6912)；``all``=五类合计
        （t:2 1324 只 89xxx-R 语义未核实 → 不拉取不暴露，严守「不确定不擅自改」）。
    us: ``nyse``(m:105, 6060) / ``nasdaq``(m:106, 2951) / ``amex``(m:107, 4882)；
        ``all``=三所合计。

对外接口：
    ``get_global_snapshot(market, board, force)`` → (rows, as_of, source)
    ``query_global(...)`` → {items, total, page, page_size, as_of, source, breadth}

**CDN 拒连留档（2026-11-15/16 实测）：** push2 clist 全集拉取依赖东财 CDN 可达窗口
（与 17.08/17.35 记录的间歇拒连同源，域名与 IP 直连可能同时进入拒连期）——拒连期
全集为空、Tab 显示空态，重试或窗口恢复后自动补齐；**成功结果磁盘缓存 24h**，期间
拒连不影响行情列表（行情走腾讯不受影响）。
"""

from __future__ import annotations

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import requests as std_requests

from .http_client import default_client

logger = logging.getLogger(__name__)

# ── 常量 ─────────────────────────────────────────────────────────────────────

_UT = "b2884a393a59ad64002292a3e90d46a5"
_CLIST_URL = "https://push2.eastmoney.com/api/qt/clist/get"
# push2 与 push2his 同为 TLS 指纹敏感的 CDN（见 eastmoney_client.py），域名直连
# 间歇被掐（系统代理干扰）时降级 IP 直连（Host 头区分子域）。
_PUSH2_IPS = ("47.112.165.11", "43.144.251.121")
_CLIST_PAGE = 100  # 服务端 pz 上限实测 100（pz=500/1000 均截断）

_TENCENT_URL = "https://qt.gtimg.cn/q={codes}"
_BATCH_SIZE = 800
_MAX_WORKERS = 6

_TTL_TRADING = 20.0
_TTL_AFTER_HOURS = 300.0

# 腾讯字段下标（hk / us 布局一致；us 独有 [35] 币种 / [38] 换手率）。
_F_NAME = 1
_F_CODE = 2
_F_PRICE = 3
_F_LAST_CLOSE = 4
_F_OPEN = 5
_F_VOLUME = 6
_F_TIME = 30
_F_CHANGE = 31
_F_CHANGE_PCT = 32
_F_HIGH = 33
_F_LOW = 34
_F_CURRENCY = 35
_F_AMOUNT = 37
_F_TURNOVER = 38
_F_PE = 39
_F_AMPLITUDE = 43
_F_MCAP_YI = 44
_F_FLOAT_MCAP_YI = 45
_F_ENG_NAME = 46

_BOARDS = {
    "hk": {"main": "m:116+t:3", "gem": "m:116+t:4", "funds": "m:116+t:1",
           "cbbc": "m:116+t:5", "warrant": "m:116+t:6"},
    "us": {"nyse": "m:105", "nasdaq": "m:106", "amex": "m:107"},
}
# board=all 的默认展开（港股排除语义未核实的 t:2 人民币柜台类）。
_BOARD_ALL = {"hk": ("main", "gem", "funds", "cbbc", "warrant"), "us": ("nyse", "nasdaq", "amex")}

_UNIVERSE_CACHE_DIR = Path(__file__).parent
_UNIVERSE_CACHE_TTL = 24 * 3600
# 不完整拉取（拒连期部分页成功）缓存 2h，尽快补全；完整拉取缓存 24h。
_UNIVERSE_CACHE_TTL_PARTIAL = 2 * 3600

_SORTABLE = {
    "code", "name", "price", "chg", "chg_pct", "volume", "amount",
    "high", "low", "open", "last_close", "turnover_pct", "pe", "amplitude",
    "mcap_yi", "float_mcap_yi",
}

_lock = threading.Lock()
_cache: dict[str, dict[str, Any]] = {}  # key = f"{market}:{board}"
# in-flight 去重：同 key 并发请求等首次拉取完成（防缓存击穿惊群——
# 一次港美股全量拉取 = clist 全集数页 + 腾讯上万行批量，惊群代价高）。
_inflight: dict[str, threading.Lock] = {}


# ── 代码全集（push2 clist 分页，磁盘日缓存） ────────────────────────────────


def _clist_page(fs: str, page: int) -> list[dict]:
    """拉一页 clist（域名直连 → IP 直连降级；IP 直连须显式绕过系统代理）。"""
    params = {
        "pn": page, "pz": _CLIST_PAGE, "po": 1, "np": 1, "ut": _UT,
        "fltt": 2, "invt": 2, "fid": "f12", "fs": fs,
        "fields": "f12,f14",
    }
    no_proxy = {"http": None, "https": None}
    for attempt in range(3):
        try:
            r = default_client.get(_CLIST_URL, params=params, timeout=10)
            diff = ((r.json().get("data") or {}).get("diff")) or []
            if diff or attempt == 2:
                return diff
        except Exception as exc:  # noqa: BLE001
            logger.debug("clist domain page=%s failed: %s", page, exc)
        for ip in _PUSH2_IPS:
            try:
                r = std_requests.get(
                    f"https://{ip}/api/qt/clist/get",
                    params=params,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                        "Referer": "https://quote.eastmoney.com/",
                        "Host": "push2.eastmoney.com",
                    },
                    timeout=10,
                    verify=False,
                    proxies=no_proxy,
                )
                diff = ((r.json().get("data") or {}).get("diff")) or []
                if diff:
                    return diff
            except Exception as exc:  # noqa: BLE001
                logger.debug("clist ip=%s page=%s failed: %s", ip, page, exc)
        time.sleep(0.3)
    return []


def _universe_cache_path(market: str, board: str) -> Path:
    return _UNIVERSE_CACHE_DIR / f".global_universe_{market}_{board}.json"


def _read_universe_cache(path: Path) -> dict | None:
    """读板块全集缓存；按 complete 标记套用 TTL（完整 24h / 不完整 2h）。"""
    if not path.exists():
        return None
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
        rows = blob.get("rows") or []
        if not rows:
            return None
        ttl = _UNIVERSE_CACHE_TTL if blob.get("complete") else _UNIVERSE_CACHE_TTL_PARTIAL
        if time.time() - blob.get("ts", 0) >= ttl:
            return None
        return blob
    except Exception as exc:  # noqa: BLE001
        logger.debug("universe cache read failed: %s", exc)
        return None


def _write_universe_cache(path: Path, rows: list[dict], complete: bool) -> None:
    try:
        path.write_text(
            json.dumps({"ts": time.time(), "rows": rows, "complete": complete}, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("universe cache write failed: %s", exc)


def _load_universe_cached(market: str, board: str) -> list[dict]:
    """板块代码全集（磁盘缓存 → push2 波次并行翻页，短页止）。

    不依赖首页 total（total 探测与分页可能落在不同 CDN 节点，实测偶发失败）：
    页 1 串行探测；其后按 30 页一波并行拉取（6 workers），波内任一页短页
    （< pz）即停。安全上限 120 页（1.2 万行，超出告警）。

    **缓存择优**：新拉取完整（短页可见）→ 覆盖缓存；新拉取不完整 → 仅当行数
    不少于缓存时覆盖（拒连期部分成功不回退既有更全缓存）；全败 → 保留缓存。
    """
    path = _universe_cache_path(market, board)
    cached = _read_universe_cache(path)

    fs = _BOARDS[market][board]
    rows_map: dict[str, dict] = {}

    def _absorb(batch: list[dict]) -> None:
        for row in batch:
            code = str(row.get("f12") or "").strip()
            if code and code not in rows_map:
                rows_map[code] = {"code": code, "name": str(row.get("f14") or ""), "board": board}

    first = _clist_page(fs, 1)
    _absorb(first)
    complete = False
    page = 2
    while page <= 120 and len(first) >= _CLIST_PAGE:
        wave = list(range(page, min(page + 30, 121)))
        with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
            batches = dict(zip(wave, pool.map(lambda p: _clist_page(fs, p), wave), strict=False))
        short = False
        for p in wave:
            batch = batches.get(p) or []
            _absorb(batch)
            if 0 < len(batch) < _CLIST_PAGE:
                short = True  # 真末页（0 行 = 拒连失败，不算末页）
        page += 30
        if short:
            complete = True
            break
    else:
        if page > 120:
            logger.warning("universe %s/%s hit page cap (120), result may be partial", market, board)
        elif 0 < len(first) < _CLIST_PAGE:
            complete = True  # 板块本身就不足一页
    rows = list(rows_map.values())

    if rows and complete:
        _write_universe_cache(path, rows, complete=True)
        return rows
    if rows and cached is None:
        # 首次部分成功也落缓存（2h TTL，尽快补全）
        _write_universe_cache(path, rows, complete=False)
        return rows
    if rows and cached is not None:
        cached_rows = cached.get("rows") or []
        if len(rows) >= len(cached_rows):
            _write_universe_cache(path, rows, complete=complete)
            return rows
        # 新拉取比缓存更差（拒连期部分成功）→ 保留缓存
        return cached_rows
    if cached is not None:
        # 全败 → 保留缓存
        return cached.get("rows") or []
    return rows


def _get_universe(market: str, board: str, force: bool = False) -> list[dict]:
    """市场板块全集；``all`` 合并已映射板块并去重（跨板块代码以首见为准）。"""
    if force:
        for b in _BOARD_ALL[market]:
            _universe_cache_path(market, b).unlink(missing_ok=True)
    boards = _BOARD_ALL[market] if board == "all" else (board,)
    merged: dict[str, dict] = {}
    for b in boards:
        for row in _load_universe_cached(market, b):
            if row["code"] not in merged:
                merged[row["code"]] = {**row, "board": row.get("board") or b}
    return list(merged.values())


# ── 腾讯批量行情 ────────────────────────────────────────────────────────────


def _tencent_prefix(market: str, code: str) -> str:
    return f"r_hk{code}" if market == "hk" else f"us{code}"


def _num(v: str) -> float | None:
    try:
        n = float(v)
    except (ValueError, TypeError):
        return None
    return n


def _parse_quote(market: str, payload: str) -> dict | None:
    """腾讯一行行情 → 行 dict；无数据（v_pv_none_match）返回 None。

    ``amount`` 元 → 亿元（与 ``market_quotes`` A 股行情列表同口径）；
    ``mcap_yi``/``float_mcap_yi`` 源值已为亿。
    """
    if "=" not in payload or "none_match" in payload:
        return None
    vals = payload.split("=", 1)[1].strip().strip('";').split("~")
    if len(vals) < 47:
        return None
    amount_raw = _num(vals[_F_AMOUNT])
    row = {
        "code": str(vals[_F_CODE] or "").split(".")[0],
        "name": vals[_F_NAME] or "",
        "price": _num(vals[_F_PRICE]),
        "last_close": _num(vals[_F_LAST_CLOSE]),
        "open": _num(vals[_F_OPEN]),
        "high": _num(vals[_F_HIGH]),
        "low": _num(vals[_F_LOW]),
        "volume": _num(vals[_F_VOLUME]),
        "chg": _num(vals[_F_CHANGE]),
        "chg_pct": _num(vals[_F_CHANGE_PCT]),
        "amount": None if amount_raw is None else amount_raw / 1e8,
        "pe": _num(vals[_F_PE]),
        "amplitude": _num(vals[_F_AMPLITUDE]),
        "mcap_yi": _num(vals[_F_MCAP_YI]),
        "float_mcap_yi": _num(vals[_F_FLOAT_MCAP_YI]),
        "eng_name": vals[_F_ENG_NAME] or "",
        "quote_time": vals[_F_TIME] or "",
    }
    if market == "us":
        row["currency"] = vals[_F_CURRENCY] or "USD"
        row["turnover_pct"] = _num(vals[_F_TURNOVER])
    else:
        row["currency"] = "HKD"
        row["turnover_pct"] = None
    return row


def _fetch_quotes(market: str, codes: list[str]) -> dict[str, dict]:
    """腾讯批量行情 → {code: quote}；单批失败不影响其他批。"""
    out: dict[str, dict] = {}
    batches = [codes[i : i + _BATCH_SIZE] for i in range(0, len(codes), _BATCH_SIZE)]

    def _one(batch: list[str]) -> None:
        q = ",".join(_tencent_prefix(market, c) for c in batch)
        try:
            r = std_requests.get(_TENCENT_URL.format(codes=q), headers={
                "User-Agent": "Mozilla/5.0",
            }, timeout=15, proxies={"http": None, "https": None})
            r.encoding = "gbk"
            for line in r.text.strip().splitlines():
                parsed = _parse_quote(market, line.strip())
                if parsed and parsed.get("code"):
                    out[parsed["code"]] = parsed
        except Exception as exc:  # noqa: BLE001
            logger.debug("tencent batch failed (%d codes): %s", len(batch), exc)

    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
        list(pool.map(_one, batches))
    return out


# ── 交易时段（近似） ────────────────────────────────────────────────────────


def _is_trading_time(market: str) -> bool:
    """交易时段近似（北京时间）：hk 09:30-16:10；us 21:30-次日 05:10（覆盖冬夏令）。

    美股凌晨段归属：周六凌晨 00:00-05:10 属周五晚盘（视为交易中），周一凌晨属
    周日晚盘（不存在，非交易）——按「昨天是否工作日」判定。
    """
    from datetime import date as _date

    now = datetime.now()
    minutes = now.hour * 60 + now.minute
    today = _date.today().weekday()
    if market == "hk":
        return now.weekday() < 5 and 9 * 60 + 30 <= minutes <= 16 * 60 + 10
    # 美股：跨日的近似窗口（21:30 → 次日 05:10）
    if now.weekday() < 5 and 21 * 60 + 30 <= minutes <= 24 * 60:
        return True
    if 0 <= minutes <= 5 * 60 + 10:
        yesterday = (today - 1) % 7
        return yesterday < 5  # 周六凌晨 ← 周五晚盘 ✓；周一凌晨 ← 周日 ✗
    return False


# ── 对外接口 ────────────────────────────────────────────────────────────────


def get_global_snapshot(market: str, board: str = "all", force: bool = False) -> tuple[list[dict], str, str]:
    """市场板块行情快照（内存缓存 + 腾讯批量 + 全集名称兜底）。"""
    market = market if market in _BOARDS else "hk"
    valid = set(_BOARDS[market]) | {"all"}
    board = board if board in valid else "all"
    key = f"{market}:{board}"

    ttl = _TTL_TRADING if _is_trading_time(market) else _TTL_AFTER_HOURS
    with _lock:
        cached = _cache.get(key)
        if cached and not force and time.time() - cached["ts"] < ttl:
            return cached["rows"], cached["as_of"], cached["source"]
        # in-flight 去重：miss 时拿本 key 的互斥锁再拉取，等待者拉取完成后
        # 走缓存命中路径（避免并发请求重复全集+批量拉取）。
        flight = _inflight.setdefault(key, threading.Lock())
    if flight.acquire(timeout=180):
        try:
            # 二次判定：等待期间可能已被首个请求填充
            with _lock:
                cached = _cache.get(key)
                if cached and not force and time.time() - cached["ts"] < ttl:
                    return cached["rows"], cached["as_of"], cached["source"]

            universe = _get_universe(market, board, force=force)
            codes = [u["code"] for u in universe]
            quotes = _fetch_quotes(market, codes)

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            rows: list[dict] = []
            for u in universe:
                q = quotes.get(u["code"])
                row = {
                    "code": u["code"],
                    "name": (q or {}).get("name") or u["name"],
                    "board": u.get("board") or board,
                    "currency": (q or {}).get("currency") or ("HKD" if market == "hk" else "USD"),
                    "eng_name": (q or {}).get("eng_name") or "",
                    "quote_time": (q or {}).get("quote_time") or "",
                    "price": (q or {}).get("price"),
                    "last_close": (q or {}).get("last_close"),
                    "open": (q or {}).get("open"),
                    "high": (q or {}).get("high"),
                    "low": (q or {}).get("low"),
                    "volume": (q or {}).get("volume"),
                    "chg": (q or {}).get("chg"),
                    "chg_pct": (q or {}).get("chg_pct"),
                    "amount": (q or {}).get("amount"),
                    "turnover_pct": (q or {}).get("turnover_pct") if market == "us" else None,
                    "pe": (q or {}).get("pe"),
                    "amplitude": (q or {}).get("amplitude"),
                    "mcap_yi": (q or {}).get("mcap_yi"),
                    "float_mcap_yi": (q or {}).get("float_mcap_yi"),
                    "market": market,
                }
                rows.append(row)

            source = f"{'腾讯' if quotes else 'push2 全集（行情批量失败）'}"
            if not quotes:
                logger.warning("global quotes batch failed for %s/%s — names-only rows", market, board)
            with _lock:
                _cache[key] = {"rows": rows, "ts": time.time(), "as_of": now_str, "source": source}
            return rows, now_str, source
        finally:
            flight.release()
    # 等待超时（拉取远超 180s）：读一次缓存（可能已有结果），否则返回空快照
    with _lock:
        cached = _cache.get(key)
        if cached:
            return cached["rows"], cached["as_of"], cached.get("source", "")
    return [], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "拉取超时"


def _matches_board(row: dict, board: str) -> bool:
    return board == "all" or row.get("board") == board


def _matches_query(row: dict, q: str) -> bool:
    if not q:
        return True
    needle = q.strip().lower()
    if not needle:
        return True
    return (
        needle in str(row.get("code") or "").lower()
        or needle in str(row.get("name") or "").lower()
        or needle in str(row.get("eng_name") or "").lower()
    )


def _matches_market(row: dict, market: str) -> bool:
    return True  # market 已由快照维度决定，保留形参对齐 filter_sort_page 契约


def filter_sort_page(
    rows: list[dict[str, Any]],
    board: str = "all",
    q: str = "",
    sort: str = "chg_pct",
    order: str = "desc",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """过滤 → 涨跌家数 → 排序 → 分页（与 ``market_quotes.filter_sort_page`` 同契约）。"""
    filtered = [r for r in rows if _matches_board(r, board) and _matches_query(r, q)]

    breadth = {"up": 0, "down": 0, "flat": 0}
    for r in filtered:
        pct = r.get("chg_pct")
        if pct is None:
            continue
        if pct > 0:
            breadth["up"] += 1
        elif pct < 0:
            breadth["down"] += 1
        else:
            breadth["flat"] += 1

    sort_key = sort if sort in _SORTABLE else "chg_pct"
    reverse = order != "asc"

    if sort_key in ("code", "name"):
        filtered.sort(key=lambda r: str(r.get(sort_key) or ""), reverse=reverse)
    else:
        # 数值排序：缺失值恒排末尾（不受 reverse 影响）
        present = [r for r in filtered if isinstance(r.get(sort_key), (int, float))]
        missing = [r for r in filtered if not isinstance(r.get(sort_key), (int, float))]
        present.sort(key=lambda r: r.get(sort_key), reverse=reverse)
        filtered = present + missing

    total = len(filtered)
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 500))
    start = (page - 1) * page_size
    items = filtered[start : start + page_size]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "breadth": breadth,
    }


def query_global(
    market: str = "hk",
    board: str = "all",
    q: str = "",
    sort: str = "chg_pct",
    order: str = "desc",
    page: int = 1,
    page_size: int = 100,
    force: bool = False,
) -> dict[str, Any]:
    """港股/美股行情分页查询（市场页「港股 / 美股」Tab）。"""
    rows, as_of, source = get_global_snapshot(market=market, board="all", force=force)
    # board 过滤在内存全集上做（快照恒拉 all，避免按板块多次拉取）
    result = filter_sort_page(
        rows, board=board, q=q, sort=sort, order=order, page=page, page_size=page_size
    )
    result["as_of"] = as_of
    result["source"] = source
    result["market"] = market
    return result


# ── 全球指数（Phase 17.39） ──────────────────────────────────────────────────

# 腾讯全球指数代码（2026-11-17 实测 10 指数全通：美股盘中 10:31 / 港股收盘 /
# A 股收盘时间戳）；日经225/富时100/DAX 等腾讯无对应代码 → 不暴露（留档）。
_GLOBAL_INDICES = [
    ("cn", "sh000001", "上证指数"),
    ("cn", "sz399001", "深证成指"),
    ("cn", "sh000300", "沪深300"),
    ("cn", "sh000688", "科创50"),
    ("hk", "hkHSI", "恒生指数"),
    ("hk", "hkHSCEI", "国企指数"),
    ("hk", "hkHSTECH", "恒生科技"),
    ("us", "usDJI", "道琼斯"),
    ("us", "usIXIC", "纳斯达克"),
    ("us", "usINX", "标普500"),
]

_indices_lock = threading.Lock()
_indices_cache: dict[str, Any] = {"rows": None, "ts": 0.0, "as_of": ""}


def _parse_index_line(payload: str) -> dict | None:
    """腾讯指数行 → {name, code, price, chg, chg_pct, quote_time}。

    三族布局（A 股 88 / 港股 78 / 美股 73 字段）共享关键下标：
    ``[1]名称 [2]代码 [3]最新价 [4]昨收 [30]时间 [31]涨跌额 [32]涨跌%``。
    """
    if "=" not in payload or "none_match" in payload:
        return None
    var, _, body = payload.strip().partition("=")
    vals = body.strip().strip('";').split("~")
    if len(vals) < 33 or not vals[3]:
        return None
    return {
        "code": str(vals[2] or "").lstrip("."),
        "name": vals[1] or "",
        "price": _num(vals[3]),
        "last_close": _num(vals[4]),
        "chg": _num(vals[31]),
        "chg_pct": _num(vals[32]),
        "quote_time": vals[30] or "",
        "tencent_var": var.strip().lstrip("v_"),
    }


def _is_trading_time_any() -> bool:
    return _is_trading_time("hk") or _is_trading_time("us")


def get_global_indices(force: bool = False) -> dict[str, Any]:
    """全球指数快照（腾讯 qt.gtimg.cn，10 指数；内存缓存 交易时段 60s / 盘后 600s）。

    与既有 A 股指数展示（``market_overview``）互补：补齐美股三大指数 + 港股三指数，
    供市场页「港股 / 美股」Tab 顶部概览条。
    """
    ttl = 60.0 if _is_trading_time_any() else 600.0
    with _indices_lock:
        cached = _indices_cache
        if cached.get("rows") and not force and time.time() - cached["ts"] < ttl:
            return {"items": cached["rows"], "as_of": cached["as_of"], "source": cached.get("source", "腾讯")}

    codes = ",".join(code for _, code, _ in _GLOBAL_INDICES)
    rows: list[dict] = []
    as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        r = std_requests.get(
            _TENCENT_URL.format(codes=codes),
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
            proxies={"http": None, "https": None},
        )
        r.encoding = "gbk"
        by_var = {}
        for line in r.text.strip().splitlines():
            parsed = _parse_index_line(line.strip())
            if parsed:
                by_var[parsed["tencent_var"]] = parsed
        for region, code, name in _GLOBAL_INDICES:
            q = by_var.get(code)
            if not q:
                continue
            rows.append({
                "region": region,
                "code": code,
                "name": q["name"] or name,
                "price": q["price"],
                "last_close": q["last_close"],
                "chg": q["chg"],
                "chg_pct": q["chg_pct"],
                "quote_time": q["quote_time"],
                "currency": {"cn": "CNY", "hk": "HKD", "us": "USD"}[region],
            })
    except Exception as exc:  # noqa: BLE001
        logger.warning("global indices failed: %s", exc)

    source = "腾讯" if rows else ""
    with _indices_lock:
        if rows:
            _indices_cache.update({"rows": rows, "ts": time.time(), "as_of": as_of, "source": source})
        else:
            cached_rows = cached.get("rows") or []
            rows = cached_rows or rows
    return {"items": rows, "as_of": as_of, "source": source}
