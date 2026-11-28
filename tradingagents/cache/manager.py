"""Unified cache manager for TradingAgents.

Replaces the old DataCache + cached_fetch_raw dual-path system.
All features go through one interface: `fetch()`.

Key format: {ticker}:{feature}:{date}:{version}:{params_hash}
Version bumping automatically invalidates stale cache entries.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

from tradingagents.config import DATA_CACHE_DIR, PG_DSN

logger = logging.getLogger(__name__)

# ── PostgreSQL connection pool (lazy) ─────────────────────────────────────────

_pg_pool: Any = None
_pg_available: bool | None = None  # None = not yet attempted

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS data_cache (
    cache_key   VARCHAR(256) NOT NULL,
    ticker      VARCHAR(16)  NOT NULL DEFAULT '',
    data_type   VARCHAR(64)  NOT NULL,
    result      JSONB        NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at  TIMESTAMPTZ,
    access_count INTEGER DEFAULT 1,
    PRIMARY KEY (cache_key, ticker)
);
CREATE INDEX IF NOT EXISTS idx_dc_data_type ON data_cache(data_type);
CREATE INDEX IF NOT EXISTS idx_dc_ticker  ON data_cache(ticker);
CREATE INDEX IF NOT EXISTS idx_dc_created ON data_cache(created_at);
CREATE INDEX IF NOT EXISTS idx_dc_expires_at ON data_cache(expires_at) WHERE expires_at IS NOT NULL;
CREATE TABLE IF NOT EXISTS data_history (
    ticker      VARCHAR(16)  NOT NULL DEFAULT '',
    data_type   VARCHAR(64)  NOT NULL,
    trade_date  DATE         NOT NULL,
    param_hash  VARCHAR(16)  NOT NULL DEFAULT '',
    result      JSONB        NOT NULL,
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (ticker, data_type, trade_date, param_hash)
);
CREATE INDEX IF NOT EXISTS idx_dh_trade_date ON data_history(trade_date);
CREATE INDEX IF NOT EXISTS idx_dh_ticker_type_date ON data_history(ticker, data_type, trade_date);
"""


def _get_pg_pool():
    global _pg_pool, _pg_available
    if _pg_available is False:
        return None
    if _pg_pool is not None:
        return _pg_pool
    try:
        from psycopg2 import pool
        _pg_pool = pool.ThreadedConnectionPool(1, 10, PG_DSN)
        _pg_available = True
        conn = _pg_pool.getconn()
        try:
            with conn.cursor() as cur:
                # Bootstrap DDL only when the table is absent — the runtime
                # account holds no table ownership, so re-running it would
                # raise even with IF NOT EXISTS.
                cur.execute("SELECT to_regclass('public.data_cache')")
                if cur.fetchone()[0] is None:
                    cur.execute(_CREATE_TABLE_SQL)
            conn.commit()
        finally:
            _pg_pool.putconn(conn)
        logger.info("PostgreSQL cache pool connected (tradingagents)")
        return _pg_pool
    except Exception as exc:
        _pg_available = False
        logger.warning("PostgreSQL unavailable, falling back to SQLite: %s", exc)
        return None


# ── Cache key builder ─────────────────────────────────────────────────────────

def _make_cache_key(
    ticker: str,
    feature: str,
    date: str,
    version: str,
    **params: Any,
) -> str:
    """Build a deterministic, versioned cache key.

    Format: {ticker}:{feature}:{date}:{version}:{params_hash}
    Changing `version` invalidates all prior cache entries for this feature.
    """
    payload = json.dumps(params, sort_keys=True, ensure_ascii=False)
    param_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"{ticker}:{feature}:{date}:{version}:{param_hash}"


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ── Box-drawing → markdown table converter ────────────────────────────────────

def _box_table_to_markdown(text: str) -> str:
    """Convert box-drawing tables (│ ┌ ─ etc) to standard markdown pipes.

    Handles U+2502 (│), U+FF5C (｜), and all standard box-drawing chars.
    """
    lines = text.split("\n")
    result: list[str] = []
    in_table = False

    for line in lines:
        has_vline = bool(re.search(r"[│｜|]", line))
        has_border = bool(re.search(r"[┌┬┐├┼┤└┴┘─]", line))

        # Pure border line → skip
        if has_border and not has_vline:
            stripped = re.sub(r"[─┌┬┐├┼┤└┴┘│｜\s]", "", line)
            if not stripped.strip():
                continue

        # Data line with vertical separators → convert
        if has_vline:
            cells = re.split(r"[│｜]", line)
            cleaned = [c.strip() for c in cells if c.strip()]
            if cleaned:
                row_str = " | ".join(cleaned)
                if not in_table or (result and result[-1] != row_str):
                    result.append(row_str)
                    in_table = True
                continue

        in_table = False
        result.append(line)

    return "\n".join(result)


# ── TTL management ────────────────────────────────────────────────────────────

_TTL_TRADING_HOURS = 4 * 3600
_TTL_AFTER_HOURS = 24 * 3600
_TTL_OHLCV = 24 * 3600
_ASTOCK_OPEN_UTC = (1, 30)
_ASTOCK_CLOSE_UTC = (7, 0)
_US_OPEN_UTC = (13, 30)
_US_CLOSE_UTC = (20, 0)


def _is_market_hours() -> bool:
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    t = now.hour * 60 + now.minute
    a_open = _ASTOCK_OPEN_UTC[0] * 60 + _ASTOCK_OPEN_UTC[1]
    a_close = _ASTOCK_CLOSE_UTC[0] * 60 + _ASTOCK_CLOSE_UTC[1]
    if a_open <= t <= a_close:
        return True
    us_open = _US_OPEN_UTC[0] * 60 + _US_OPEN_UTC[1]
    us_close = _US_CLOSE_UTC[0] * 60 + _US_CLOSE_UTC[1]
    return us_open <= t <= us_close


def _ttl_for_type(data_type: str) -> int:
    # Ticket 11: an explicit per-feature declaration always wins. Everything
    # without one keeps the historical behaviour (ohlcv 24h, otherwise
    # 4h during market hours / 24h after close) — no entry, no change.
    override = _FEATURE_TTL_OVERRIDES.get(data_type)
    if override is not None:
        return override
    if data_type == "ohlcv":
        return _TTL_OHLCV
    return _TTL_TRADING_HOURS if _is_market_hours() else _TTL_AFTER_HOURS


# ── Per-feature TTL declarations (ticket 11) ─────────────────────────────────
#
# Phase 9 spec §6 assigns each data type its own freshness (e.g. institutional
# holdings are quarterly → 72h; analyst ratings move fast → 6h), but only ohlcv
# had a special case. Feature registries declare their TTLs here at import time;
# unregistered features fall through to the defaults above.

_FEATURE_TTL_OVERRIDES: dict[str, int] = {}


def register_feature_ttl(feature: str, ttl_seconds: int) -> None:
    """Declare the cache TTL (seconds) for one feature.

    Later registrations overwrite earlier ones; non-positive values are ignored
    so a misconfigured declaration can never disable caching entirely.
    """
    if ttl_seconds and int(ttl_seconds) > 0:
        _FEATURE_TTL_OVERRIDES[feature] = int(ttl_seconds)


def feature_ttl(feature: str) -> int:
    """Effective TTL for a feature (declaration if present, default otherwise)."""
    return _ttl_for_type(feature)


# ── CacheManager ──────────────────────────────────────────────────────────────

class CacheManager:
    """Unified cache for all TradingAgents data.

    Replaces both DataCache and cached_fetch_raw.

    Usage::

        mgr = CacheManager(data_dir, "001232", version="1.0")

        # Simple get/set
        cached = mgr.get("balance_sheet", "2026-09-01")
        if cached is None:
            data = fetch_from_api(...)
            mgr.set("balance_sheet", "2026-09-01", data)

        # Context-manager style (replaces cached_fetch_raw)
        with mgr.fetch("hot_stocks", "2026-09-01", source_fn=api_fn) as (data, hit):
            process(data)
    """

    SCHEMA_VERSIONS: dict[str, str] = {
        "ohlcv": "1.0",
        "technical_indicators": "1.0",
        "balance_sheet": "2.0",
        "income_statement": "2.0",
        "cashflow": "2.0",
        "insider_transactions": "2.0",
        "hot_stocks": "1.0",
        "northbound_flow": "1.0",
        "dragon_tiger": "1.0",
        "chip_distribution": "1.0",
        "concept_blocks": "1.0",
        "lockup_expiry": "1.0",
        "profit_forecast": "1.0",
        # 2026-10: fixed the EM profit-forecast column mapping (previously read
        # nonexistent columns, so every row was blank) — bump invalidates the
        # all-blank cached payloads.
        "analyst_rating": "2.0",
        "industry_comparison": "1.0",
        # 2026-10: 机构持股 was mis-sourced from stock_jgdy_detail_em (机构调研,
        # whose rows parsed all-blank). Re-sourced to 新浪 stock_institute_hold
        # with a new schema — bump invalidates the blank cached payloads.
        "institutional_hold": "2.0",
        # Phase 10: TongDaXin data menu — 2.0 invalidated the old dict cache;
        # Phase 13 bumped to 2.1 for the structured fund parsers.
        "fund_purchase": "2.1",
        "fund_announcement": "2.1",
        "fund_scale": "2.1",
        "fund_open_info": "2.1",
        "industry_chain_categories": "2.1",
        "industry_chain_chains": "2.1",
        "industry_chain_overview": "2.2",
        "industry_list": "2.1",
        "industry_commodity": "2.1",
        "industry_data_overview": "2.1",
        # Phase 13 batch: macro features now emit structured payloads
        # (parsers changed) — bumped to invalidate the passthrough-era cache
        "macro_gdp": "2.2",
        "macro_pmi": "2.1",
        "macro_overview": "2.0",
        # Phase 13 batch: ipo features now emit structured payloads
        "ipo_declaration": "2.1",
        "ipo_listing": "2.1",
        # Phase 13 batch: margin features now emit structured payloads
        # 2026-11-28: 升版本作废旧缓存——ruff F811 修复曾短暂使 _call_margin_detail
        # 闭包捕获旧绑定，integration 测试期间真实函数把 2099-12-31 空载荷写入 PG
        "margin_detail": "2.2",
        "margin_market_stat": "2.1",
        # 2026-09-29: margin_industry re-sourced to RPTA_WEB_BKJYMXN (was a
        # placeholder overview) — structured board distribution now.
        "margin_industry": "2.1",
        # Phase 13 batch: calendar / dragon-tiger activity structured payloads
        "investment_calendar": "2.2",
        "seat_activity": "2.1",
        "stock_activity": "2.1",
        # Phase 13 batch: survey / market-stats / futures structured payloads
        "survey_interaction": "2.1",
        "market_statistics": "2.1",
        "futures_position": "2.1",
        # Ticket 09: SZSE-backed name changes / derived ST changes
        "company_name_changes": "2.1",
        "st_changes": "2.1",
        # 2026-09-28: holder_num switched to RPT_HOLDERNUM_DET (history, not latest-only)
        "holder_num": "2.2",
        # Ticket 08: hk_ipo re-sourced to aastocks (was mislabeled A-share data)
        "hk_ipo": "2.1",
        # 2026-09-29: 商誉（东财 datacenter 特色数据，新接入）+ 股东大会
        "goodwill_market": "1.0",
        "goodwill_industry": "1.0",
        "goodwill_stock": "1.0",
        "goodwill_predict": "1.0",
        "shareholder_meeting": "1.0",
        # 2026-09-29: 再融资（增发/配股）+ 估值分析 + 高管持股（东财 datacenter 新接入）
        "seo_detail": "1.0",
        "rights_issue": "1.0",
        "valuation_analysis": "1.0",
        "executive_hold": "1.0",
        # 2026-09-29: 三个孤儿 feature 转结构化（原 passthrough 缓存 payload 为空 dict，
        # 升版本作废，避免旧空缓存命中后结构化面板拿不到 items；2.1 = 增减持列名归一 +
        # SZSE 直连分页改版后再失效一次）
        "insider_change_chart": "2.1",
        "stock_info_panel": "2.0",
        # 2026-09-29: get_macro_cpi 修「取最老 20 条」为「最新 20 条」，升版本作废旧缓存
        "macro_cpi": "2.0",
        # 2026-09-30: 公司大事（重大合同/并购重组）（东财 datacenter 新接入）
        "major_contract": "1.0",
        "mna_activity": "1.0",
        # 2026-10-01: 委托理财 + 预约披露（东财 datacenter 新接入）
        "wealth_mgmt": "1.0",
        "wealth_mgmt_stat": "1.0",
        "disclosure_appoint": "1.0",
        # 2026-10-01: 转融通（东财 datacenter 新接入；明细为 2024-09-30 冻结历史）
        "lending_detail": "1.0",
        "lending_monthly": "1.0",
        "lending_rate": "1.0",
        # 2026-10-01: 停复牌 + 公司证券投资（东财 datacenter 新接入）
        "suspend_resume": "1.0",
        "stock_investment": "1.0",
        # 2026-10-02: 业绩报表（东财 datacenter 新接入；季报级）
        "earnings_report": "1.1",
        # 2026-10-02: 核心题材（东财 F10 新接入；低频）
        "core_themes": "1.0",
        # 2026-10-02: 涨停板行情五池（东财 push2ex 新接入；日频）
        "zt_pool": "1.0",
        "dt_pool": "1.0",
        "zb_pool": "1.0",
        "qs_pool": "1.0",
        "cx_pool": "1.0",
        # 2026-10-02: 千股千评（东财 datacenter 新接入；日频）
        "stock_comment": "1.0",
        # 2026-10-02: 指数成分股（东财 datacenter 新接入；日频快照）
        "index_constituents": "1.0",
        # 2026-10-02: 一致行动人（东财 datacenter 新接入；报告期频）
        "concerted_action": "1.0",
        # 2026-10-02: 股东/高管增减持排名（东财 gdggcg 域新接入；快照日频）
        "holder_change_rank": "1.0",
        # 2026-10-02: 沪深港通（东财 hsgt 域新接入；日频/报告期）
        "hsgt_flow": "1.0",
        # 2026-10-02: 国家队 / 重要机构持股（东财 gjdcg 域新接入；报告期频）
        "national_hold": "1.0",
        # 2026-10-02: 沪深港通持股（东财 hsgtcg 域新接入；报告期/日频）
        # 1.1: 新增北向持股个股排行 / 北向机构持股排行两视图（Phase 17.14）
        "hsgt_hold": "1.1",
        # 2026-10-02: 机构持仓股（东财 zlsj 域新接入；季报级）
        "inst_hold_rank": "1.0",
        # 2026-10-02: 限售解禁（东财 xsjj 域新接入；解禁日历日频）
        "share_lift": "1.0",
        # 2026-10-03: 股东户数排行（东财 gdhs 域新接入；报告期快照）
        "holder_num_rank": "1.0",
        # 2026-10-03: 打新收益率（东财 RPTA_APP_IPOAPPLY 新接入；上市日频）
        "ipo_yield": "1.0",
        # 2026-10-03: 宏观·银行货币（东财 cjsj 域新接入；RRR 事件驱动 / 信贷月频）
        "macro_rrr": "1.0",
        "macro_credit": "1.0",
        # 2026-10-03: 机构调研明细（东财 RPT_ORG_SURVEY 新接入；公告日频）
        "org_survey": "1.0",
        # 2026-10-03: 货币供应量 M2/M1/M0（东财 RPT_ECONOMY_CURRENCY_SUPPLY 新接入；月频）
        "macro_supply": "1.0",
        # 2026-10-03: 宏观·增长与需求（东财 RPT_ECONOMY_TOTAL_RETAIL/INDUS_GROW/ASSET_INVEST 新接入；月频）
        "macro_retail": "1.0",
        "macro_industrial": "1.0",
        "macro_investment": "1.0",
        # 2026-10-03: 宏观·对外经济（东财 RPT_ECONOMY_CUSTOMS/GOLD_CURRENCY 新接入；月频）
        "macro_customs": "1.0",
        "macro_reserves": "1.0",
        # 2026-10-03: 宏观·财政收支（东财 RPT_ECONOMY_INCOME/TAX 新接入；月/季频）
        "macro_fiscal_income": "1.0",
        "macro_tax": "1.0",
        # 2026-10-04: 宏观·景气与价格指数（东财 RPT_ECONOMY_BOOM_INDEX/FAITH_INDEX/GOODS_INDEX 新接入；季/月频）
        "macro_boom_index": "1.0",
        "macro_consumer_confidence": "1.0",
        "macro_goods_index": "1.0",
        # 2026-10-04: 宏观·货币补充与外商直接投资（东财 RPT_ECONOMY_FOREX_DEPOSIT/FOREX_LOAN/FDI_NEW 新接入）
        "macro_forex_deposit": "1.0",
        "macro_forex_loan": "1.0",
        "macro_fdi": "1.0",
        # 2026-10-04: 宏观·房价指数（东财 RPT_ECONOMY_HOUSE_PRICE 新接入；月频）
        "macro_house_price": "1.0",
        # 2026-10-04: 宏观·利率与国债收益率（东财 RPTA_WEB_RATE/TREASURYYIELD 新接入）
        "macro_lpr": "1.0",
        "macro_treasury_yield": "1.0",
        # 2026-10-04: 资金流向历史（东财 push2his fflow daykline 新接入；日频）
        "stock_fund_flow_hist": "1.0",
        "market_fund_flow_hist": "1.0",
        # 2026-10-04: 成品油价格（东财 cjsj 域 RPTA_WEB_YJ_* 新接入；调价周期约 10 日）
        "macro_oil_price": "1.0",
        "macro_oil_adjust": "1.0",
        # 2026-10-05: 龙虎榜·机构与个股统计（东财 lhb 域 RPT_* 新接入；榜单/周期统计）
        "lhb_org_daily": "1.0",
        "lhb_org_seat": "1.0",
        "lhb_stock_statistic": "1.0",
        # 2026-11-14: 龙虎榜·营业部统计（东财 lhb 域营业部维度 RPT_* 新接入）+
        # 个股融资融券历史（rzrq 域个股维度）+ 宏观 PPI（cjsj 域）
        "lhb_seat_daily": "1.0",
        "lhb_seat_statistic": "1.0",
        "lhb_seat_return": "1.0",
        "margin_stock_hist": "1.0",
        "macro_ppi": "1.0",
        # 2026-11-14: 融资融券·板块区间明细（rzrq 域区间口径）+
        # 全国股票交易统计月度（cjsj 域）+ 个股资金流排名（push2 clist，17.08 留档复测恢复）
        "margin_board_interval": "1.0",
        "stock_trade_statistic": "1.0",
        "stock_fund_flow_rank": "1.0",
        # 2026-11-15: 融资融券·市场历史（rzrq 域市场维度时序）+
        # 股东/高管增减持·市场概况（gdggcg 域汇总时序，GDSCTJ/GGSCTJ 语义破解）
        "margin_market_hist": "1.0",
        "holder_change_summary": "1.0",
        # 2026-11-15: 十大股东（F10 域，与 free_holders 十大流通股东互补）
        "top_holders": "1.0",
        # 2026-11-19: 板块资金流历史（push2his fflow secid=90.BKxxxx，行业/概念板块）
        "board_fund_flow_hist": "1.0",
        # 2026-11-28: 大笔成交复盘（腾讯 T-1 分笔归档）
        "tick_big_trades": "1.0",
    }

    def __init__(self, data_dir: str | Path, ticker: str, version: str | None = None):
        self._data_dir = Path(data_dir)
        self._ticker = ticker.upper()
        self._pg = _get_pg_pool()
        self._sqlite: Any = None
        self._hits = 0
        self._misses = 0
        self._default_version = version or "1.0"

        if self._pg is None:
            self._init_sqlite()

    # ── SQLite fallback ─────────────────────────────────────────────────

    def _init_sqlite(self):
        import sqlite3
        cache_dir = self._data_dir / "data_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._sqlite = sqlite3.connect(
            str(cache_dir / f"{self._ticker}.db"), check_same_thread=False
        )
        # check_same_thread=False 允许跨线程共享连接，但 sqlite3 要求调用方自行
        # 串行化——否则并发 get/set 会间歇性抛 InterfaceError（CI py3.12/3.13
        # 实测抓到）。实例级叶子锁：持有期不获取其它锁，无死锁链。
        self._sqlite_lock = threading.Lock()
        self._sqlite.execute("PRAGMA journal_mode=WAL")
        self._sqlite.execute("""
            CREATE TABLE IF NOT EXISTS data_cache (
                cache_key TEXT PRIMARY KEY,
                data_type TEXT NOT NULL,
                result TEXT NOT NULL,
                created_at REAL NOT NULL,
                access_count INTEGER DEFAULT 1
            )
        """)
        self._sqlite.execute(
            "CREATE INDEX IF NOT EXISTS idx_data_type ON data_cache(data_type)"
        )
        self._sqlite.commit()

    # ── Public API ────────────────────────────────────────────────────────

    def get(self, feature: str, date: str, **params: Any) -> dict | None:
        """Get cached data, or None on miss/expiry."""
        version = self.SCHEMA_VERSIONS.get(feature, self._default_version)
        key = _make_cache_key(self._ticker, feature, date, version, **params)

        if self._pg:
            return self._pg_get(key, feature)
        if self._sqlite:
            return self._sqlite_get(key)
        self._misses += 1
        return None

    def set(self, feature: str, date: str, data: Any, **params: Any) -> None:
        """Store data in cache and archive a permanent daily snapshot to PG."""
        version = self.SCHEMA_VERSIONS.get(feature, self._default_version)
        key = _make_cache_key(self._ticker, feature, date, version, **params)

        if self._pg:
            self._pg_set(key, feature, data)
            self._pg_archive(feature, date, data, **params)
        elif self._sqlite:
            self._sqlite_set(key, feature, data)

    def clear(self, feature: str | None = None) -> int:
        """Delete cache entries. If feature is None, clear all."""
        if self._pg:
            conn = self._pg.getconn()
            try:
                with conn.cursor() as cur:
                    # Invalidate instead of DELETE: the runtime role
                    # (ta_runtime) has no DELETE grant on data_cache. Setting
                    # expires_at to the past makes _pg_get treat the row as a
                    # miss, and the next write UPSERTs over it.
                    if feature:
                        cur.execute(
                            "UPDATE data_cache SET expires_at = to_timestamp(0) "
                            "WHERE ticker = %s AND data_type = %s",
                            (self._ticker, feature),
                        )
                    else:
                        cur.execute(
                            "UPDATE data_cache SET expires_at = to_timestamp(0) WHERE ticker = %s",
                            (self._ticker,),
                        )
                    n = cur.rowcount
                conn.commit()
                return n
            finally:
                self._pg.putconn(conn)
        elif self._sqlite:
            with self._sqlite_lock:
                if feature:
                    cur = self._sqlite.execute(
                        "DELETE FROM data_cache WHERE data_type = ?", (feature,)
                    )
                else:
                    cur = self._sqlite.execute("DELETE FROM data_cache")
                self._sqlite.commit()
                return cur.rowcount
        return 0

    def stats(self) -> dict:
        total = 0
        by_type: dict = {}
        if self._pg:
            conn = self._pg.getconn()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT COUNT(*) FROM data_cache WHERE ticker = %s",
                        (self._ticker,),
                    )
                    total = cur.fetchone()[0]
                    cur.execute(
                        "SELECT data_type, COUNT(*) FROM data_cache WHERE ticker = %s GROUP BY data_type",
                        (self._ticker,),
                    )
                    for row in cur.fetchall():
                        by_type[row[0]] = row[1]
            finally:
                self._pg.putconn(conn)
        elif self._sqlite:
            with self._sqlite_lock:
                total = self._sqlite.execute(
                    "SELECT COUNT(*) FROM data_cache"
                ).fetchone()[0]
                for row in self._sqlite.execute(
                    "SELECT data_type, COUNT(*) FROM data_cache GROUP BY data_type"
                ):
                    by_type[row[0]] = row[1]
        return {
            "ticker": self._ticker,
            "hits": self._hits,
            "misses": self._misses,
            "total_entries": total,
            "by_type": by_type,
            "hit_rate": (
                f"{self._hits / (self._hits + self._misses) * 100:.1f}%"
                if (self._hits + self._misses) > 0
                else "n/a"
            ),
        }

    def close(self):
        if self._sqlite:
            with self._sqlite_lock, suppress(Exception):
                self._sqlite.close()

    # ── PostgreSQL internals ──────────────────────────────────────────────

    def _pg_get(self, key: str, feature: str) -> dict | None:
        conn = self._pg.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT result, EXTRACT(EPOCH FROM created_at)::float AS created_at, "
                    "EXTRACT(EPOCH FROM expires_at)::float AS expires_at "
                    "FROM data_cache WHERE cache_key = %s AND ticker = %s",
                    (key, self._ticker),
                )
                row = cur.fetchone()
                if row is None:
                    self._misses += 1
                    return None
                result_json, created_at, expires_at = row
                # Honour an explicit expires_at (used by clear() to invalidate
                # without DELETE); otherwise fall back to created_at + TTL.
                if expires_at is not None:
                    expired = time.time() > expires_at
                else:
                    expired = time.time() - created_at > _ttl_for_type(feature)
                if expired:
                    # Expired: treat as a miss. The next write UPSERTs over the
                    # row (ON CONFLICT ... DO UPDATE), so we must NOT DELETE here
                    # — the runtime role (ta_runtime) holds only SELECT/INSERT/
                    # UPDATE on data_cache, and a DELETE would raise
                    # "permission denied" and abort every cache read.
                    self._misses += 1
                    return None
                cur.execute(
                    "UPDATE data_cache SET access_count = access_count + 1 WHERE cache_key = %s AND ticker = %s",
                    (key, self._ticker),
                )
            conn.commit()
            # Phase 17.46 深层修复：data_cache.result 列为 **JSONB**——psycopg2
            # 读出时已自动反序列化为 Python 对象（dict/list/str/int/…），此前对
            # 它二次 json.loads 导致**字符串缓存（raw markdown 主形态）永远
            # ValueError → miss**（PG 模式下字符串缓存从未生效，每次重新拉取）。
            # 现直接返回反序列化结果；仅对 text 列历史数据（带 JSON 双引号的
            # 字符串）做防御性 loads；NULL → miss。
            if result_json is None:
                self._misses += 1
                return None
            if isinstance(result_json, str) and result_json:
                try:
                    payload = json.loads(result_json)
                except (TypeError, ValueError):
                    # jsonb 标量字符串（psycopg2 已反序列化，非 JSON 文本）→ 原样
                    payload = result_json
            else:
                payload = result_json
            self._hits += 1
            return payload
        except Exception as exc:
            conn.rollback()
            logger.warning("PG cache read failed: %s", exc)
            self._misses += 1
            return None
        finally:
            self._pg.putconn(conn)

    def _pg_set(self, key: str, feature: str, data: Any) -> None:
        conn = self._pg.getconn()
        try:
            with conn.cursor() as cur:
                now = time.time()
                expires_at = now + _ttl_for_type(feature)
                cur.execute(
                    """INSERT INTO data_cache (cache_key, ticker, data_type, result, created_at, expires_at, access_count)
                       VALUES (%s, %s, %s, %s, to_timestamp(%s), to_timestamp(%s), 1)
                       ON CONFLICT (cache_key, ticker) DO UPDATE SET
                         result = EXCLUDED.result,
                         data_type = EXCLUDED.data_type,
                         created_at = EXCLUDED.created_at,
                         expires_at = EXCLUDED.expires_at,
                         access_count = data_cache.access_count + 1""",
                    (key, self._ticker, feature,
                     json.dumps(data, ensure_ascii=False), now, expires_at),
                )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.warning("PG cache write failed: %s", exc)
        finally:
            self._pg.putconn(conn)

    # (archive: see _pg_archive below)

    def _pg_archive(self, feature: str, date: str, data: Any, **params: Any) -> None:
        """永久归档每日快照到 data_history（不随 TTL/清缓存删除）。

        主键 (ticker, data_type, trade_date, param_hash)：
        同日重复写入仅更新结果（保留当日最终快照），不同参数变体各自保留。
        date 非日期格式（如 "latest"）时按当天归档。
        """
        trade_date = date if _DATE_RE.match(date or "") else time.strftime("%Y-%m-%d")
        payload = json.dumps(params, sort_keys=True, ensure_ascii=False)
        param_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        conn = self._pg.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO data_history (ticker, data_type, trade_date, param_hash, result, updated_at)
                       VALUES (%s, %s, %s, %s, %s, to_timestamp(%s))
                       ON CONFLICT (ticker, data_type, trade_date, param_hash) DO UPDATE SET
                         result = EXCLUDED.result,
                         updated_at = EXCLUDED.updated_at
                       WHERE data_history.result IS DISTINCT FROM EXCLUDED.result""",
                    (self._ticker, feature, trade_date, param_hash,
                     json.dumps(data, ensure_ascii=False), time.time()),
                )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.warning("PG archive write failed (%s/%s): %s", self._ticker, feature, exc)
        finally:
            self._pg.putconn(conn)

    # ── SQLite internals ──────────────────────────────────────────────────

    def _sqlite_get(self, key: str) -> dict | None:
        with self._sqlite_lock:
            row = self._sqlite.execute(
                "SELECT result, created_at, data_type FROM data_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if row is None:
                self._misses += 1
                return None
            result_json, created_at, data_type = row
            effective_ttl = _ttl_for_type(data_type)
            if time.time() - created_at > effective_ttl:
                self._sqlite.execute("DELETE FROM data_cache WHERE cache_key = ?", (key,))
                self._sqlite.commit()
                self._misses += 1
                return None
            try:
                self._sqlite.execute(
                    "UPDATE data_cache SET access_count = access_count + 1 WHERE cache_key = ?",
                    (key,),
                )
                self._sqlite.commit()
            except Exception:
                pass
            self._hits += 1
            return json.loads(result_json)

    def _sqlite_set(self, key: str, feature: str, data: Any) -> None:
        with self._sqlite_lock:
            try:
                self._sqlite.execute(
                    """INSERT OR REPLACE INTO data_cache
                       (cache_key, data_type, result, created_at, access_count)
                       VALUES (?, ?, ?, ?, 1)""",
                    (key, feature, json.dumps(data, ensure_ascii=False), time.time()),
                )
                self._sqlite.commit()
            except Exception as exc:
                logger.warning("SQLite cache write failed: %s", exc)

    # ── High-level fetch (replaces cached_fetch_raw) ──────────────────────

    # In-flight 去重（Phase 17.46 平台级加固）：同一 (ticker, feature, date,
    # params) 并发 miss 时只跑一次 source_fn——避免多标签页/多客户端同时打开
    # 同一 Tab 触发重复网络拉取。锁为 per-key 叶子锁（持有期不获取其它锁，
    # 无死锁链），source_fn 异常由 finally 保证释放。
    _inflight_registry_lock = threading.Lock()
    _inflight_locks: dict[str, threading.Lock] = {}

    @contextmanager
    def fetch(
        self,
        feature: str,
        date: str,
        source_fn: Callable[[], Any],
        convert_box: bool = False,
        **params: Any,
    ) -> Generator:
        """Unified cache-aware data fetch.

        Usage::

            with mgr.fetch("hot_stocks", "2026-09-01", source_fn=api_fn) as (data, hit):
                process(data)

        On cache hit: yields (cached_data, True) without calling source_fn.
        On cache miss: calls source_fn(), caches result, yields (data, False).
        Concurrent misses on the same key collapse into one source_fn call
        (in-flight dedup); waiters re-check the cache after acquiring.
        """
        key = _make_cache_key(self._ticker, feature, date, self.SCHEMA_VERSIONS.get(feature, self._default_version), **params)

        cached = self.get(feature, date, **params)
        if cached is not None:
            yield cached, True
            return

        with self._inflight_registry_lock:
            flight = self._inflight_locks.setdefault(key, threading.Lock())
        if flight.acquire(timeout=300):
            try:
                # 二次判定：等待期间可能已被首个请求写入缓存
                cached = self.get(feature, date, **params)
                if cached is not None:
                    yield cached, True
                    return

                raw = source_fn()

                # Optional: convert box-drawing tables to markdown
                if convert_box and isinstance(raw, str):
                    raw = _box_table_to_markdown(raw)

                self.set(feature, date, raw, **params)
                yield raw, False
            finally:
                flight.release()
        else:
            # 等待 5 分钟仍未拿到（首个请求极慢/挂起）：跑一次兜底拉取，
            # 语义与无去重时一致（宁可重复拉取也不挂起调用方）。
            raw = source_fn()
            if convert_box and isinstance(raw, str):
                raw = _box_table_to_markdown(raw)
            self.set(feature, date, raw, **params)
            yield raw, False


# ── Backward-compatible helpers ──────────────────────────────────────────────

# Singleton cache directory
_CACHE_DIR = DATA_CACHE_DIR.parent

_instances: dict[str, CacheManager] = {}


def get_cache(ticker: str) -> CacheManager:
    """Get or create a CacheManager for a ticker. Returns singleton per ticker."""
    key = ticker.upper()
    if key not in _instances:
        _instances[key] = CacheManager(_CACHE_DIR, ticker)
    return _instances[key]


def clear_cache(ticker: str | None = None, feature: str | None = None):
    """Clear cache entries (both PostgreSQL and SQLite backends)."""
    if ticker:
        get_cache(ticker).clear(feature)
        return

    # No ticker: clear every known cache namespace.
    # 1. Live CacheManager instances (covers the PG backend — SQLite files
    #    may not exist for PG-backed managers, so globbing alone misses them)
    for mgr in list(_instances.values()):
        mgr.clear(feature)
    # 2. Remaining PG rows (e.g. "MARKET" namespace not yet instantiated)
    pool = _get_pg_pool()
    if pool is not None:
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                # Invalidate (no DELETE grant for the runtime role); see clear().
                if feature:
                    cur.execute(
                        "UPDATE data_cache SET expires_at = to_timestamp(0) WHERE data_type = %s",
                        (feature,),
                    )
                else:
                    cur.execute("UPDATE data_cache SET expires_at = to_timestamp(0)")
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.warning("PG cache clear-all failed: %s", exc)
        finally:
            pool.putconn(conn)
    # 3. SQLite files on disk
    import glob as _glob
    for db_path in _glob.glob(str(_CACHE_DIR / "data_cache" / "*.db")):
        t = Path(db_path).stem
        get_cache(t).clear(feature)
