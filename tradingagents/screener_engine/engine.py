"""ScreenerEngine — stock screening with filters, templates, and LLM.

This is the deep module's main class. It provides three methods:

1. screen() — structured filter-based screening
2. screen_natural() — LLM natural language screening
3. get_templates() — preset screening templates
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import pandas as pd

from tradingagents.data_center import DataCenter

from .models import (
    Filter,
    FilterOperator,
    ScreenerResult,
    ScreenerTemplate,
    SCREEN_FIELDS,
)

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# Preset templates
# ═══════════════════════════════════════════════════════════════════════════════

PRESET_TEMPLATES: list[ScreenerTemplate] = [
    ScreenerTemplate(
        id="value",
        name="价值股筛选",
        description="低PE/PB、高股息率的价值型股票",
        category="value",
        filters=[
            Filter("pe_ratio", FilterOperator.LT, 15),
            Filter("pb_ratio", FilterOperator.LT, 2),
            Filter("dividend_yield", FilterOperator.GT, 3),
            Filter("roe", FilterOperator.GT, 10),
        ],
        sort_by="dividend_yield",
        tags=["价值投资", "防御型"],
    ),
    ScreenerTemplate(
        id="growth",
        name="成长股筛选",
        description="高增长、高ROE的成长型股票",
        category="growth",
        filters=[
            Filter("revenue_growth", FilterOperator.GT, 20),
            Filter("profit_growth", FilterOperator.GT, 25),
            Filter("roe", FilterOperator.GT, 15),
            Filter("market_cap", FilterOperator.GT, 50_000_000_000),
        ],
        sort_by="profit_growth",
        tags=["成长投资", "进攻型"],
    ),
    ScreenerTemplate(
        id="momentum",
        name="动量突破",
        description="放量突破、资金流入的强势股",
        category="momentum",
        filters=[
            Filter("change_pct", FilterOperator.GT, 3),
            Filter("volume_ratio", FilterOperator.GT, 2),
            Filter("turnover_rate", FilterOperator.GT, 5),
        ],
        sort_by="volume_ratio",
        tags=["短线", "动量"],
    ),
    ScreenerTemplate(
        id="oversold",
        name="超跌反弹",
        description="RSI超卖、跌幅较大的反弹机会",
        category="technical",
        filters=[
            Filter("rsi_14", FilterOperator.LT, 30),
            Filter("change_pct", FilterOperator.LT, -5),
        ],
        sort_by="rsi_14",
        tags=["短线", "反弹"],
    ),
    ScreenerTemplate(
        id="large_cap",
        name="大盘蓝筹",
        description="市值500亿以上的蓝筹股",
        category="fundamental",
        filters=[
            Filter("market_cap", FilterOperator.GT, 50_000_000_000),
            Filter("pe_ratio", FilterOperator.LT, 25),
            Filter("dividend_yield", FilterOperator.GT, 2),
        ],
        sort_by="market_cap",
        tags=["蓝筹", "稳健"],
    ),
    ScreenerTemplate(
        id="small_cap_growth",
        name="小盘成长",
        description="市值50-200亿、高增长的小盘股",
        category="growth",
        filters=[
            Filter("market_cap", FilterOperator.BETWEEN, 5_000_000_000, 20_000_000_000),
            Filter("profit_growth", FilterOperator.GT, 30),
            Filter("roe", FilterOperator.GT, 12),
        ],
        sort_by="profit_growth",
        tags=["小盘", "成长"],
    ),
    ScreenerTemplate(
        id="dividend",
        name="高股息策略",
        description="高股息率、低波动的防御型股票",
        category="value",
        filters=[
            Filter("dividend_yield", FilterOperator.GT, 4),
            Filter("pe_ratio", FilterOperator.LT, 20),
            Filter("debt_ratio", FilterOperator.LT, 60),
        ],
        sort_by="dividend_yield",
        tags=["股息", "防御"],
    ),
    ScreenerTemplate(
        id="low_pe",
        name="低估值",
        description="PE低于行业平均的低估股票",
        category="value",
        filters=[
            Filter("pe_ratio", FilterOperator.LT, 10),
            Filter("pb_ratio", FilterOperator.LT, 1.5),
            Filter("market_cap", FilterOperator.GT, 10_000_000_000),
        ],
        sort_by="pe_ratio",
        tags=["估值", "价值"],
    ),
    ScreenerTemplate(
        id="high_volatility",
        name="高波动",
        description="高振幅、适合短线交易的股票",
        category="technical",
        filters=[
            Filter("amplitude", FilterOperator.GT, 5),
            Filter("turnover_rate", FilterOperator.GT, 8),
            Filter("volume_ratio", FilterOperator.GT, 1.5),
        ],
        sort_by="amplitude",
        tags=["短线", "波动"],
    ),
    ScreenerTemplate(
        id="northbound",
        name="北向资金流入",
        description="北向资金连续流入的股票",
        category="fundamental",
        filters=[
            Filter("northbound_flow", FilterOperator.GT, 0),
            Filter("northbound_days", FilterOperator.GTE, 3),
        ],
        sort_by="northbound_flow",
        tags=["北向", "外资"],
    ),
]


# ═══════════════════════════════════════════════════════════════════════════════
# Filter evaluation
# ═══════════════════════════════════════════════════════════════════════════════


def _apply_filter(value: Any, f: Filter) -> bool:
    """Apply a single filter to a value. Returns True if it matches."""
    if value is None:
        return False

    try:
        val = float(value)
    except (ValueError, TypeError):
        # String comparison for non-numeric fields
        val_str = str(value).lower()
        f_val_str = str(f.value).lower()
        if f.operator == FilterOperator.EQ:
            return val_str == f_val_str
        elif f.operator == FilterOperator.CONTAINS:
            return f_val_str in val_str
        elif f.operator == FilterOperator.IN:
            if isinstance(f.value, (list, tuple)):
                return val_str in [str(v).lower() for v in f.value]
            return val_str == f_val_str
        return False

    if f.operator == FilterOperator.GT:
        return val > f.value
    elif f.operator == FilterOperator.LT:
        return val < f.value
    elif f.operator == FilterOperator.GTE:
        return val >= f.value
    elif f.operator == FilterOperator.LTE:
        return val <= f.value
    elif f.operator == FilterOperator.EQ:
        return abs(val - f.value) < 1e-10
    elif f.operator == FilterOperator.NEQ:
        return abs(val - f.value) >= 1e-10
    elif f.operator == FilterOperator.BETWEEN:
        return f.value <= val <= (f.value2 or f.value)
    elif f.operator == FilterOperator.IN:
        if isinstance(f.value, (list, tuple)):
            return val in [float(v) for v in f.value]
        return abs(val - f.value) < 1e-10

    return False


# ── NL query parsing (§13 #3 offline fallback) ───────────────────────────────
#
# 规则表驱动的离线解析器（HTTP 主路径为 LLM 结构化解析）。支持：
# * 字段别名表（中/英）+ 比较词归一（前置「大于/超过/高于 → GT、不低于/至少 → GTE、
#   小于/低于 → LT、不超过/至多 → LTE」；后置「以上 → GTE、以下/以内 → LTE」）
# * 数值区间「a 到 b / a-b / between a and b」→ BETWEEN（自动 min/max）
# * 单位换算：市值/流通市值 万亿/千亿/亿/千万/万 → 元
# * 行业关键词（CONTAINS）与北向/外资意图；排序意图（按涨幅排序/市值最大/PE 最低…）

_NL_NUM = r"(\d+(?:\.\d+)?)"
_NL_SCALE_CAP = {"万亿": 1e12, "千亿": 1e11, "亿": 1e8, "千万": 1e7, "万": 1e4}

# field → (别名 alternation, 数值单位换算表或 None)
_NL_FIELD_RULES: list[tuple[str, str, dict[str, float] | None]] = [
    ("pe_ratio", r"(?:pe|市盈率)", None),
    ("pb_ratio", r"(?:pb|市净率)", None),
    ("roe", r"(?:roe|净资产收益率)", None),
    ("market_cap", r"(?:总市值|市值)", _NL_SCALE_CAP),
    ("float_market_cap", r"流通市值", _NL_SCALE_CAP),
    ("change_pct", r"(?:涨跌幅|涨幅|跌幅)", None),
    ("turnover_rate", r"(?:换手率|换手)", None),
    ("volume_ratio", r"(?:量比|vol_ratio)", None),
    ("dividend_yield", r"(?:股息率|股息)", None),
    ("profit_growth", r"(?:净利润?增长|利润增长|净利增长|增长)", None),
    ("revenue_growth", r"(?:营收增长|营业收入增长)", None),
    ("rsi_14", r"rsi\s*14|rsi", None),
    ("price", r"(?:股价|价格)", None),
]

_NL_GT_WORDS = {"大于", "超过", "高于"}
_NL_GTE_WORDS = {"大于等于", "不低于", "至少"}
_NL_LT_WORDS = {"小于", "低于"}
_NL_LTE_WORDS = {"小于等于", "不超过", "至多"}

_NL_INDUSTRY_KEYWORDS = [
    "半导体", "新能源", "人工智能", "白酒", "医药", "银行", "券商", "保险",
    "地产", "煤炭", "钢铁", "有色", "电力", "军工", "汽车", "消费", "科技",
    "金融",
]

_NL_SORT_RULES: list[tuple[str, str, bool]] = [
    (r"按\s*(涨幅|市值|股息|换手率?|换手)\s*(?:降序|排序|从高到低|排行)", "change_pct", False),
    (r"涨幅(?:最高|最大|排行|最多)|涨得最多", "change_pct", False),
    (r"市值(?:最大|最高|排行)", "market_cap", False),
    (r"(?:股息率?|股息)(?:最高|最大)", "dividend_yield", False),
    (r"(?:pe|市盈率|估值)\s*最低", "pe_ratio", True),
    (r"换手(?:率)?(?:最高|排行)|最活跃", "turnover_rate", False),
]


def _nl_scale(field: str | None, unit: str | None) -> float:
    """单位 → 换算系数（市值类字段）；其余字段恒 1（% 剥离）。"""
    if not unit:
        return 1.0
    if field in ("market_cap", "float_market_cap"):
        return _NL_SCALE_CAP.get(unit, 1.0)
    return 1.0


def _nl_val(field: str | None, raw: str, unit: str | None) -> float:
    return float(raw) * _nl_scale(field, unit)


def parse_nl_query(query: str) -> tuple[list[Filter], tuple[str, bool] | None]:
    """把自然语言选股查询解析为 (filters, 排序意图)。离线规则解析（LLM 回退）。"""
    criteria: list[Filter] = []
    q = query.lower()
    seen: set[tuple[str, str]] = set()

    def _append(field: str, op: FilterOperator, v: float, v2: float | None = None) -> None:
        key = (field, op.value)
        if key not in seen:
            seen.add(key)
            criteria.append(Filter(field, op, v, v2))

    for field, alias, _scale in _NL_FIELD_RULES:
        # 1) 区间：alias [在] num [单位] (到|至|-|~|—|和|与|and) num [单位]
        m = re.search(
            rf"{alias}\s*(?:在)?\s*{_NL_NUM}\s*(万亿|千亿|亿|千万|万)?\s*"
            rf"(?:到|至|-|~|—|和|与|and)\s*{_NL_NUM}\s*(万亿|千亿|亿|千万|万)?",
            q,
        )
        if m:
            # 首数无单位时继承次数单位（「50-200亿」→ 两端均亿）
            va = _nl_val(field, m.group(1), m.group(2) or m.group(4))
            vb = _nl_val(field, m.group(3), m.group(4))
            if va > vb:
                va, vb = vb, va
            _append(field, FilterOperator.BETWEEN, va, vb)
            continue

        # 2) 前置比较：alias 比较词 num [单位/%]
        m = re.search(
            rf"{alias}\s*((?:>=|≥|大于等于|不低于|至少|大于|超过|高于|>))\s*"
            rf"{_NL_NUM}\s*(万亿|千亿|亿|千万|万|%)?",
            q,
        )
        if m:
            word = m.group(1)
            op = FilterOperator.GTE if word in _NL_GTE_WORDS or word in (">=", "≥") else FilterOperator.GT
            _append(field, op, _nl_val(field, m.group(2), (m.group(3) or "").replace("%", "")))
            continue
        m = re.search(
            rf"{alias}\s*((?:<=|≤|小于等于|不超过|至多|小于|低于|<))\s*"
            rf"{_NL_NUM}\s*(万亿|千亿|亿|千万|万|%)?",
            q,
        )
        if m:
            word = m.group(1)
            op = FilterOperator.LTE if word in _NL_LTE_WORDS or word in ("<=", "≤") else FilterOperator.LT
            _append(field, op, _nl_val(field, m.group(2), (m.group(3) or "").replace("%", "")))
            continue

        # 3) 后置比较：alias num [单位/%] 以上|以下|以内
        m = re.search(
            rf"{alias}\s*{_NL_NUM}\s*(万亿|千亿|亿|千万|万|%)?\s*(以上|以下|以内)",
            q,
        )
        if m:
            v = _nl_val(field, m.group(1), (m.group(2) or "").replace("%", ""))
            op = FilterOperator.GTE if m.group(3) == "以上" else FilterOperator.LTE
            _append(field, op, v)
            continue

    # 行业关键词（CONTAINS，取第一个命中）
    for keyword in _NL_INDUSTRY_KEYWORDS:
        if keyword in q:
            _append("industry", FilterOperator.CONTAINS, keyword)
            break

    # 北向/外资意图
    if "北向" in q or "外资" in q:
        _append("northbound_flow", FilterOperator.GT, 0)

    # 排序意图
    sort_intent: tuple[str, bool] | None = None
    for pat, sort_by, ascending in _NL_SORT_RULES:
        if re.search(pat, q):
            m = re.search(r"按\s*(涨幅|市值|股息|换手率?|换手)", q)
            if m:
                mapping = {
                    "涨幅": "change_pct",
                    "市值": "market_cap",
                    "股息": "dividend_yield",
                    "换手率": "turnover_rate",
                    "换手": "turnover_rate",
                }
                sort_by = mapping.get(m.group(1), sort_by)
            sort_intent = (sort_by, ascending)
            break

    return criteria, sort_intent


# ═══════════════════════════════════════════════════════════════════════════════
# ScreenerEngine
# ═══════════════════════════════════════════════════════════════════════════════


class ScreenerEngine:
    """Screener Engine — deep module with small interface.

    Interface (3 methods)::

        engine = ScreenerEngine()
        results = engine.screen(criteria, sort_by="pe_ratio", limit=20)
        results = engine.screen_natural("PE<20 消费股")
        templates = engine.get_templates()

    Implementation hides: filter compilation, stock ranking, template
    management, and LLM query parsing.
    """

    def __init__(self, data_center: DataCenter | None = None) -> None:
        self._data = data_center or DataCenter()
        self._templates = {t.id: t for t in PRESET_TEMPLATES}
        self._stock_pool: pd.DataFrame | None = None

    # ── Public interface ──────────────────────────────────────────────────

    def screen(
        self,
        criteria: list[Filter],
        sort_by: str | None = None,
        ascending: bool = False,
        limit: int = 50,
    ) -> list[ScreenerResult]:
        """Screen stocks using structured filter criteria.

        Args:
            criteria: List of Filter objects.
            sort_by: Field to sort results by.
            ascending: Sort direction.
            limit: Maximum number of results.

        Returns:
            List of ScreenerResult objects, sorted by score.
        """
        pool = self._get_stock_pool()
        if pool.empty:
            return []

        # Apply filters
        mask = pd.Series(True, index=pool.index)
        matched_counts = pd.Series(0, index=pool.index)

        for f in criteria:
            if f.field not in pool.columns:
                continue
            filter_mask = pool[f.field].apply(lambda v, flt=f: _apply_filter(v, flt))
            mask = mask & filter_mask
            matched_counts = matched_counts + filter_mask.astype(int)

        filtered = pool[mask].copy()
        if filtered.empty:
            return []

        # Add match counts
        filtered["_matched"] = matched_counts[mask]

        # Sort
        if sort_by and sort_by in filtered.columns:
            filtered = filtered.sort_values(sort_by, ascending=ascending)

        # Limit
        filtered = filtered.head(limit)

        # Convert to results
        results = []
        for _, row in filtered.iterrows():
            results.append(ScreenerResult(
                ticker=str(row.get("ticker", "")),
                name=str(row.get("name", "")),
                score=float(row.get("_matched", 0)) / len(criteria) * 100 if criteria else 0,
                matched_filters=int(row.get("_matched", 0)),
                data=row.to_dict(),
            ))

        return results

    def screen_natural(
        self,
        query: str,
        limit: int = 50,
    ) -> list[ScreenerResult]:
        """Screen stocks using natural language query (offline rules + LLM fallback).

        离线规则解析（``parse_nl_query``，§13 #3）：中文/ASCII 比较词、区间、单位、
        行业关键词、排序意图；HTTP 主路径为 LLM 结构化解析，本方法为其离线回退。

        Args:
            query: Natural language query in Chinese/English.
            limit: Maximum number of results.

        Returns:
            List of ScreenerResult objects.
        """
        criteria, sort_intent = parse_nl_query(query)
        if not criteria:
            return []
        kwargs: dict[str, Any] = {}
        if sort_intent:
            kwargs["sort_by"], kwargs["ascending"] = sort_intent
        return self.screen(criteria, limit=limit, **kwargs)

    def get_templates(self) -> list[ScreenerTemplate]:
        """Get all preset screening templates.

        Returns:
            List of ScreenerTemplate objects.
        """
        return list(self._templates.values())

    def get_template(self, template_id: str) -> ScreenerTemplate | None:
        """Get a specific template by ID."""
        return self._templates.get(template_id)

    def run_template(
        self,
        template_id: str,
        sort_by: str | None = None,
        ascending: bool | None = None,
        limit: int = 50,
    ) -> list[ScreenerResult]:
        """Run a preset template.

        Args:
            template_id: Template ID (e.g., "value", "growth").
            sort_by: Override template's sort_by.
            ascending: Override template's ascending.
            limit: Maximum results.

        Returns:
            List of ScreenerResult objects.
        """
        template = self._templates.get(template_id)
        if template is None:
            return []

        return self.screen(
            template.filters,
            sort_by=sort_by or template.sort_by,
            ascending=ascending if ascending is not None else template.ascending,
            limit=limit,
        )

    def evaluate_row(self, row: dict[str, Any], filters: list[Filter]) -> list[bool]:
        """Evaluate filters against a single stock row.

        Per-filter match results (not AND-collapsed), so callers can score
        partial matches. This is the single comparison implementation for
        the whole codebase — the HTTP screener service delegates here.

        Args:
            row: One stock's data keyed by field name.
            filters: Filters to evaluate.

        Returns:
            List of booleans parallel to *filters*.
        """
        return [_apply_filter(row.get(f.field), f) for f in filters]

    # ── Private helpers ───────────────────────────────────────────────────

    def _get_stock_pool(self) -> pd.DataFrame:
        """Get the stock pool for screening.

        In a real implementation, this would fetch from a data source.
        For now, we return an empty DataFrame (callers should provide data).
        """
        if self._stock_pool is not None:
            return self._stock_pool

        # Try to get from A-stock hot stocks list
        try:
            from tradingagents.dataflows.a_stock.hot_stocks import get_hot_stocks
            result = get_hot_stocks()
            if result and isinstance(result, pd.DataFrame):
                self._stock_pool = result
                return self._stock_pool
        except Exception:
            pass

        return pd.DataFrame()

    def set_stock_pool(self, pool: pd.DataFrame) -> None:
        """Manually set the stock pool for screening."""
        self._stock_pool = pool

    def _parse_query_with_llm(self, query: str) -> list[Filter]:
        """Parse a natural language query into filter criteria (offline rules).

        薄委托到模块级 :func:`parse_nl_query`（§13 #3 规则表离线解析）。
        """
        criteria, _sort_intent = parse_nl_query(query)
        return criteria
