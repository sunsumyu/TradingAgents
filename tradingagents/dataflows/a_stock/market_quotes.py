"""全市场行情快照（约 5,500+ 只 A 股，含北交所）。

为「全市场行情列表」提供一次性批量行情 + 内存缓存 + 过滤/排序/分页。

数据路径：
    1. 代码全集：``get_universe_codes()``（新浪 hs_a 分页，0/3/6/4/8/92 开头，
       含北交所，磁盘日缓存 ``.market_universe.json``）。
    2. 批量行情：腾讯 ``qt.gtimg.cn``，按批（默认 800 只/批）并发拉取；
       单批失败不影响其他批。腾讯单次 URL 约 900 只上限，实测 800 稳定。
    3. 降级：腾讯整体失败时读 PostgreSQL ``stock_snapshot_archive`` 最新快照
       （stream='A'，仅沪深 0/3/6），仅含价格/成交量，PE/PB/市值留空。

对外接口：
    ``get_market_snapshot(force=False)`` → (rows, as_of, source)
    ``query_market(...)`` → {items, total, page, page_size, as_of, source, breadth}
"""

from __future__ import annotations

import contextlib
import json
import logging
import threading
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 腾讯单次请求安全上限（URL 长度约束，实测 900 可用，1000 报 414）。
_BATCH_SIZE = 800
_MAX_WORKERS = 6

# 内存缓存 TTL：交易时段 20s（略大于前端 15s 轮询，避免每次轮询都触发全量重拉），
# 盘后 5 分钟。
_TTL_TRADING = 20.0
_TTL_AFTER_HOURS = 300.0

# 腾讯行情字段下标（详见 tencent_quote.py / 实测 88 字段布局）。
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
_F_AMOUNT_WAN = 37
_F_TURNOVER = 38
_F_PE_TTM = 39
_F_AMPLITUDE = 43
_F_MCAP_YI = 44
_F_FLOAT_MCAP_YI = 45
_F_PB = 46
_F_LIMIT_UP = 47
_F_LIMIT_DOWN = 48
_F_VOL_RATIO = 49

_lock = threading.Lock()
_cache: dict[str, Any] = {"rows": None, "ts": 0.0, "as_of": "", "source": ""}


# ── 市场 / 板块分类 ──────────────────────────────────────────────────────────


def market_of(code: str) -> str:
    """6 位代码 → 市场：sh / sz / bj。"""
    if code.startswith(("6", "9")):
        # 900xxx 为沪 B；92xxxx 为北交所新代码
        return "bj" if code.startswith("92") else "sh"
    if code.startswith(("8", "4")):
        return "bj"
    return "sz"


def board_of(code: str) -> str:
    """6 位代码 → 板块：main / star / gem / bse。"""
    if code.startswith(("688", "689")):
        return "star"
    if code.startswith(("300", "301", "302")):
        return "gem"
    if code.startswith(("8", "4", "92")):
        return "bse"
    return "main"


def _keep_universe_code(code: str) -> bool:
    """新浪 hs_a 全量里挑 A 股：沪深 (0/3/6) + 北交所 (4/8/92)。

    排除 900xxx（沪 B）——92 开头是北交所 2024-10 起的新代码段，
    必须在"9 → 沪"规则之前单独判断。
    """
    if len(code) != 6 or not code.isdigit():
        return False
    if code.startswith("92"):
        return True
    return code[0] in ("0", "3", "4", "6", "8")


def _tencent_prefix(code: str) -> str:
    """6 位代码 → 腾讯行情前缀。

    与 utils.get_prefix 的差异：43/83/87/88 等 4/8 开头是北交所
    （get_prefix 会把 4 开头误判为深市），这里显式归 bj。
    """
    if code.startswith("92") or code[0] in ("4", "8"):
        return "bj"
    if code.startswith(("6", "9")):
        return "sh"
    return "sz"


# ── 代码全集（含北交所，新浪 hs_a 分页拉取，日缓存） ────────────────────────

_UNIVERSE_CACHE = Path(__file__).parent / ".market_universe.json"
_UNIVERSE_CACHE_TTL = 24 * 3600


def get_universe_codes() -> list[str]:
    """全 A 股代码全集（沪深 + 北交所），磁盘缓存 24h。

    新浪 ``Market_Center.getHQNodeData`` 每页硬上限 100 行，
    hs_a ≈ 5,576 行（含北交所 351 只）→ 约 56 页，冷拉 ≈ 40s。
    """
    if _UNIVERSE_CACHE.exists():
        age = time.time() - _UNIVERSE_CACHE.stat().st_mtime
        if age < _UNIVERSE_CACHE_TTL:
            try:
                codes = json.loads(_UNIVERSE_CACHE.read_text())
                if codes:
                    return codes
            except Exception:
                pass  # 缓存损坏 → 重新拉取

    import urllib.request

    codes: list[str] = []
    page = 1
    while page <= 80:  # 硬上限防死循环
        url = (
            "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php"
            f"/Market_Center.getHQNodeData?page={page}&num=100&sort=symbol&asc=1"
            "&node=hs_a&symbol=&_s_r_a=init"
        )
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "Mozilla/5.0")
        req.add_header("Referer", "https://finance.sina.com.cn/")
        data = None
        for attempt in range(3):
            try:
                raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
                data = json.loads(raw)
                break
            except Exception as exc:
                if attempt < 2:
                    time.sleep(2)
                else:
                    logger.warning("universe page %d failed after 3 attempts: %s", page, exc)
        if not data:
            break
        for item in data:
            code = str(item.get("code", ""))
            if _keep_universe_code(code):
                codes.append(code)
        if len(data) < 100:
            break
        page += 1
        time.sleep(0.1)

    codes = sorted(set(codes))
    if codes:
        with contextlib.suppress(Exception):
            _UNIVERSE_CACHE.write_text(json.dumps(codes))
    return codes


# ── 腾讯批量解析 ─────────────────────────────────────────────────────────────


def _parse_tencent_payload(raw: str) -> dict[str, dict[str, Any]]:
    """解析腾讯批量报价文本 → {code: row}。"""
    out: dict[str, dict[str, Any]] = {}
    for line in raw.strip().split(";"):
        if '"' not in line or "=" not in line:
            continue
        vals = line.split('"')[1].split("~")
        if len(vals) < 50:
            continue
        code = vals[_F_CODE].strip()
        if len(code) != 6 or not code.isdigit():
            continue
        price = _f(vals[_F_PRICE])
        if price is None or price <= 0:
            continue
        out[code] = {
            "code": code,
            "name": vals[_F_NAME].strip(),
            "price": price,
            "change": _f(vals[_F_CHANGE]) or 0.0,
            "change_pct": _f(vals[_F_CHANGE_PCT]) or 0.0,
            "open": _f(vals[_F_OPEN]),
            "high": _f(vals[_F_HIGH]),
            "low": _f(vals[_F_LOW]),
            "last_close": _f(vals[_F_LAST_CLOSE]),
            "volume": _f(vals[_F_VOLUME]),
            "amount": _round(_f(vals[_F_AMOUNT_WAN]) / 1e4, 4) if _f(vals[_F_AMOUNT_WAN]) is not None else None,  # 万元 → 亿元
            "turnover_pct": _f(vals[_F_TURNOVER]),
            "pe_ttm": _f(vals[_F_PE_TTM]),
            "pb": _f(vals[_F_PB]),
            "amplitude": _f(vals[_F_AMPLITUDE]),
            "mcap_yi": _f(vals[_F_MCAP_YI]),
            "float_mcap_yi": _f(vals[_F_FLOAT_MCAP_YI]),
            "volume_ratio": _f(vals[_F_VOL_RATIO]),
            "limit_up": _f(vals[_F_LIMIT_UP]),
            "limit_down": _f(vals[_F_LIMIT_DOWN]),
            "market": market_of(code),
            "board": board_of(code),
        }
    return out


def _f(value: str) -> float | None:
    try:
        if value is None or value == "" or value == "-":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _round(v: float | None, digits: int) -> float | None:
    return None if v is None else round(v, digits)


def _fetch_batch(codes: list[str]) -> dict[str, dict[str, Any]]:
    """拉取一批（≤ ~900 只）行情，异常返回空字典。"""
    if not codes:
        return {}
    import urllib.request

    prefixed = [f"{_tencent_prefix(c)}{c}" for c in codes]
    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    try:
        raw = urllib.request.urlopen(req, timeout=15).read().decode("gbk", errors="ignore")
    except Exception as exc:  # 单批失败隔离
        logger.warning("Tencent quote batch failed (%d codes): %s", len(codes), exc)
        return {}
    return _parse_tencent_payload(raw)


def fetch_full_market_quotes(
    codes: Iterable[str] | None = None,
    batch_size: int = _BATCH_SIZE,
    workers: int = _MAX_WORKERS,
) -> dict[str, dict[str, Any]]:
    """并发批量拉取全市场行情（含北交所）。"""
    if codes is None:
        codes = get_universe_codes()
    code_list = list(codes)
    if not code_list:
        return {}

    batches = [code_list[i : i + batch_size] for i in range(0, len(code_list), batch_size)]
    merged: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for part in ex.map(_fetch_batch, batches):
            if part:
                merged.update(part)
    return merged


# ── PostgreSQL 降级 ──────────────────────────────────────────────────────────


def fallback_from_pg() -> dict[str, dict[str, Any]]:
    """腾讯不可用时，读 stock_snapshot_archive 最新快照（仅价格/量）。"""
    try:
        import psycopg2

        from tradingagents.config import PG_DSN

        from .utils import _build_name_code_map

        conn = psycopg2.connect(PG_DSN)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT max(ts) FROM stock_snapshot_archive WHERE stream = 'A'"
                )
                row = cur.fetchone()
                latest = row[0] if row else None
                if latest is None:
                    return {}
                cur.execute(
                    """
                    SELECT ticker, price, last_close, volume
                    FROM stock_snapshot_archive
                    WHERE stream = 'A' AND ts = %s
                    """,
                    (latest,),
                )
                records = cur.fetchall()
        finally:
            conn.close()
    except Exception as exc:
        logger.warning("PG snapshot fallback failed: %s", exc)
        return {}

    try:
        _, code_to_name = _build_name_code_map()
    except Exception:
        code_to_name = {}

    out: dict[str, dict[str, Any]] = {}
    for ticker, price, last_close, volume in records:
        code = str(ticker).strip()
        if not price or price <= 0:
            continue
        change = (price - last_close) if last_close else None
        change_pct = (change / last_close * 100) if (change is not None and last_close) else None
        out[code] = {
            "code": code,
            "name": code_to_name.get(code, code),
            "price": round(float(price), 2),
            "change": round(change, 4) if change is not None else None,
            "change_pct": round(change_pct, 4) if change_pct is not None else None,
            "open": None,
            "high": None,
            "low": None,
            "last_close": round(float(last_close), 4) if last_close else None,
            "volume": volume,
            "amount": None,
            "turnover_pct": None,
            "pe_ttm": None,
            "pb": None,
            "amplitude": None,
            "mcap_yi": None,
            "float_mcap_yi": None,
            "volume_ratio": None,
            "limit_up": None,
            "limit_down": None,
            "market": market_of(code),
            "board": board_of(code),
        }
    return out


# ── 快照（内存缓存） ─────────────────────────────────────────────────────────


def _is_trading_hours() -> bool:
    now = datetime.now()
    t = now.hour * 60 + now.minute
    if now.weekday() >= 5:
        return False
    return (9 * 60 + 15) <= t <= (15 * 60 + 5)


def _ttl() -> float:
    return _TTL_TRADING if _is_trading_hours() else _TTL_AFTER_HOURS


def get_market_snapshot(force: bool = False) -> tuple[list[dict[str, Any]], str, str]:
    """返回 (rows, as_of, source)，带内存缓存。

    rows 已按 code 排序；as_of 为 ISO 时间戳；source 为 ``tencent`` 或 ``pg_snapshot``。
    """
    now = time.time()
    with _lock:
        if (
            not force
            and _cache["rows"] is not None
            and (now - _cache["ts"]) < _ttl()
        ):
            return _cache["rows"], _cache["as_of"], _cache["source"]

    quotes = fetch_full_market_quotes()
    source = "tencent"
    if not quotes:
        quotes = fallback_from_pg()
        source = "pg_snapshot"

    rows = sorted(quotes.values(), key=lambda r: r["code"])
    as_of = datetime.now().isoformat(timespec="seconds")

    with _lock:
        _cache["rows"] = rows
        _cache["ts"] = time.time()
        _cache["as_of"] = as_of
        _cache["source"] = source
    return rows, as_of, source


# ── 过滤 / 排序 / 分页（纯函数，便于单测） ──────────────────────────────────

_SORTABLE = {
    "code",
    "name",
    "price",
    "change",
    "change_pct",
    "volume",
    "amount",
    "turnover_pct",
    "pe_ttm",
    "pb",
    "amplitude",
    "mcap_yi",
    "float_mcap_yi",
    "volume_ratio",
}


def _matches_market(row: dict[str, Any], market: str) -> bool:
    if market in ("", "all"):
        return True
    return row.get("market") == market


def _matches_board(row: dict[str, Any], board: str) -> bool:
    if board in ("", "all"):
        return True
    return row.get("board") == board


def _matches_query(row: dict[str, Any], q: str) -> bool:
    if not q:
        return True
    ql = q.strip().lower()
    if not ql:
        return True
    return ql in str(row.get("code", "")).lower() or ql in str(row.get("name", "")).lower()


def _sort_value(row: dict[str, Any], key: str) -> Any:
    v = row.get(key)
    if key in ("code", "name"):
        return str(v or "")
    # 数值缺失排最后：用 -inf/+inf 由排序方向决定，这里统一给 None 标记
    return v


def filter_sort_page(
    rows: list[dict[str, Any]],
    market: str = "all",
    board: str = "all",
    q: str = "",
    sort: str = "change_pct",
    order: str = "desc",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """过滤 → 涨跌家数 → 排序 → 分页。"""
    filtered = [
        r
        for r in rows
        if _matches_market(r, market) and _matches_board(r, board) and _matches_query(r, q)
    ]

    breadth = {"up": 0, "down": 0, "flat": 0}
    for r in filtered:
        pct = r.get("change_pct")
        if pct is None:
            continue
        if pct > 0:
            breadth["up"] += 1
        elif pct < 0:
            breadth["down"] += 1
        else:
            breadth["flat"] += 1

    sort_key = sort if sort in _SORTABLE else "change_pct"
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


def query_market(
    market: str = "all",
    board: str = "all",
    q: str = "",
    sort: str = "change_pct",
    order: str = "desc",
    page: int = 1,
    page_size: int = 100,
    force: bool = False,
) -> dict[str, Any]:
    """对外主入口：取快照并返回分页结果。"""
    rows, as_of, source = get_market_snapshot(force=force)
    result = filter_sort_page(
        rows,
        market=market,
        board=board,
        q=q,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
    )
    result["as_of"] = as_of
    result["source"] = source
    return result
