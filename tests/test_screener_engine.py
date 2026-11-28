"""Unit tests for the screener_engine module."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradingagents.screener_engine import (
    Filter,
    FilterOperator,
    ScreenerEngine,
    ScreenerResult,
    ScreenerTemplate,
    SCREEN_FIELDS,
)


# ═══════════════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture
def sample_stock_pool() -> pd.DataFrame:
    """Generate sample stock pool for screening."""
    return pd.DataFrame({
        "ticker": ["600519", "000858", "000001", "601318", "000333"],
        "name": ["贵州茅台", "五粮液", "平安银行", "中国平安", "美的集团"],
        "pe_ratio": [30.5, 25.2, 5.8, 9.5, 15.3],
        "pb_ratio": [10.2, 7.5, 0.6, 1.2, 3.8],
        "market_cap": [2000e8, 500e8, 3000e8, 4000e8, 800e8],
        "roe": [30.0, 25.0, 12.0, 15.0, 20.0],
        "dividend_yield": [1.5, 2.0, 5.0, 4.0, 3.5],
        "change_pct": [2.5, -1.0, 0.5, 1.2, 3.0],
        "volume_ratio": [1.2, 0.8, 1.5, 1.1, 2.0],
        "turnover_rate": [0.5, 1.2, 0.3, 0.8, 1.5],
        "rsi_14": [65.0, 45.0, 30.0, 55.0, 70.0],
        "revenue_growth": [15.0, 20.0, 8.0, 12.0, 25.0],
        "profit_growth": [18.0, 22.0, 10.0, 15.0, 28.0],
    })


@pytest.fixture
def screener_engine():
    """Create a ScreenerEngine with mocked data center."""
    engine = ScreenerEngine.__new__(ScreenerEngine)
    engine._data = None
    engine._stock_pool = None
    engine._templates = {}
    return engine


# ═══════════════════════════════════════════════════════════════════════════════
# Model tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestModels:
    def test_filter_creation(self):
        f = Filter("pe_ratio", FilterOperator.LT, 15)
        assert f.field == "pe_ratio"
        assert f.operator == FilterOperator.LT

    def test_filter_between(self):
        f = Filter("market_cap", FilterOperator.BETWEEN, 5e9, 20e9)
        assert f.value2 == 20e9

    def test_screener_result(self):
        r = ScreenerResult(
            ticker="600519",
            name="贵州茅台",
            score=85.0,
            matched_filters=4,
        )
        assert r.ticker == "600519"
        assert r.score == 85.0

    def test_screen_fields_count(self):
        assert len(SCREEN_FIELDS) >= 50

    def test_screen_fields_chinese(self):
        assert "市盈率" in SCREEN_FIELDS.values()
        assert "市净率" in SCREEN_FIELDS.values()


# ═══════════════════════════════════════════════════════════════════════════════
# Filter application tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestFilterApplication:
    def test_lt_filter(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("pe", FilterOperator.LT, 15)
        assert _apply_filter(10, f) is True
        assert _apply_filter(20, f) is False

    def test_gt_filter(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("roe", FilterOperator.GT, 15)
        assert _apply_filter(20, f) is True
        assert _apply_filter(10, f) is False

    def test_between_filter(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("cap", FilterOperator.BETWEEN, 5, 20)
        assert _apply_filter(10, f) is True
        assert _apply_filter(3, f) is False
        assert _apply_filter(25, f) is False

    def test_eq_filter(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("name", FilterOperator.EQ, "test")
        assert _apply_filter("test", f) is True
        assert _apply_filter("other", f) is False

    def test_contains_filter(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("industry", FilterOperator.CONTAINS, "消费")
        assert _apply_filter("食品消费", f) is True
        assert _apply_filter("科技", f) is False

    def test_none_value_returns_false(self):
        from tradingagents.screener_engine.engine import _apply_filter
        f = Filter("pe", FilterOperator.LT, 15)
        assert _apply_filter(None, f) is False


# ═══════════════════════════════════════════════════════════════════════════════
# ScreenerEngine tests
# ═══════════════════════════════════════════════════════════════════════════════


class TestScreenerEngine:
    def test_screen_empty_pool(self, screener_engine):
        screener_engine._stock_pool = pd.DataFrame()
        results = screener_engine.screen([Filter("pe", FilterOperator.LT, 15)])
        assert results == []

    def test_screen_single_filter(self, screener_engine, sample_stock_pool):
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen(
            [Filter("pe_ratio", FilterOperator.LT, 10)],
            sort_by="pe_ratio",
        )
        assert len(results) > 0
        # Should include 平安银行 (PE=5.8) and 中国平安 (PE=9.5)
        tickers = [r.ticker for r in results]
        assert "000001" in tickers
        assert "601318" in tickers

    def test_screen_multiple_filters(self, screener_engine, sample_stock_pool):
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen([
            Filter("pe_ratio", FilterOperator.LT, 20),
            Filter("roe", FilterOperator.GT, 15),
        ])
        # PE<20 AND ROE>15: 美的集团 (PE=15.3, ROE=20)
        # 五粮液 PE=25.2 fails PE<20, 平安银行 ROE=12 fails ROE>15
        assert len(results) >= 1
        tickers = [r.ticker for r in results]
        assert "000333" in tickers

    def test_screen_with_limit(self, screener_engine, sample_stock_pool):
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen(
            [Filter("pe_ratio", FilterOperator.LT, 100)],
            limit=2,
        )
        assert len(results) <= 2

    def test_get_templates(self, screener_engine):
        from tradingagents.screener_engine.engine import PRESET_TEMPLATES
        screener_engine._templates = {t.id: t for t in PRESET_TEMPLATES}
        templates = screener_engine.get_templates()
        assert len(templates) >= 10
        ids = [t.id for t in templates]
        assert "value" in ids
        assert "growth" in ids

    def test_get_template_by_id(self, screener_engine):
        from tradingagents.screener_engine.engine import PRESET_TEMPLATES
        screener_engine._templates = {t.id: t for t in PRESET_TEMPLATES}
        t = screener_engine.get_template("value")
        assert t is not None
        assert t.name == "价值股筛选"

    def test_run_template(self, screener_engine, sample_stock_pool):
        from tradingagents.screener_engine.engine import PRESET_TEMPLATES
        screener_engine._stock_pool = sample_stock_pool
        screener_engine._templates = {t.id: t for t in PRESET_TEMPLATES}
        results = screener_engine.run_template("low_pe")
        # low_pe: PE<10, PB<1.5, Market Cap>100亿
        # Should include 平安银行 (PE=5.8, PB=0.6, Cap=3000亿)
        tickers = [r.ticker for r in results]
        assert "000001" in tickers

    def test_set_stock_pool(self, screener_engine, sample_stock_pool):
        screener_engine.set_stock_pool(sample_stock_pool)
        assert screener_engine._stock_pool is not None
        assert len(screener_engine._stock_pool) == 5

    def test_screen_natural_pe(self, screener_engine, sample_stock_pool):
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen_natural("PE<10")
        tickers = [r.ticker for r in results]
        assert "000001" in tickers

    def test_screen_natural_roe(self, screener_engine, sample_stock_pool):
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen_natural("ROE>20")
        tickers = [r.ticker for r in results]
        assert "600519" in tickers  # ROE=30


    def test_parse_nl_chinese_compare_words(self):
        """中文比较词归一（Phase 17.41，§13 #3 离线解析强化）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        criteria, _ = parse_nl_query("市盈率低于20")
        assert [(f.field, f.operator) for f in criteria] == [("pe_ratio", FilterOperator.LT)]

        criteria, _ = parse_nl_query("涨幅 5% 以上")
        assert [(f.field, f.operator) for f in criteria] == [("change_pct", FilterOperator.GTE)]

        criteria, _ = parse_nl_query("股息率至少4")
        assert [(f.field, f.operator) for f in criteria] == [("dividend_yield", FilterOperator.GTE)]

        criteria, _ = parse_nl_query("换手率超过8")
        assert [(f.field, f.operator) for f in criteria] == [("turnover_rate", FilterOperator.GT)]

    def test_parse_nl_interval_with_units(self):
        """区间解析（a-b / a 到 b 之间，首数无单位继承次数单位）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        criteria, _ = parse_nl_query("市值 50-200亿")
        assert len(criteria) == 1
        f = criteria[0]
        assert (f.field, f.operator) == ("market_cap", FilterOperator.BETWEEN)
        assert f.value == pytest.approx(5_000_000_000)
        assert f.value2 == pytest.approx(20_000_000_000)

        criteria, _ = parse_nl_query("市值在50亿到200亿之间")
        assert criteria[0].value == pytest.approx(5_000_000_000)
        assert criteria[0].value2 == pytest.approx(20_000_000_000)

    def test_parse_nl_cap_units(self):
        """市值单位换算（大于100亿 → 1e10 元；千亿 → 1e11）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        criteria, _ = parse_nl_query("市值大于100亿")
        assert criteria[0].value == pytest.approx(1e10)

        criteria, _ = parse_nl_query("市值超过2千亿")
        assert criteria[0].value == pytest.approx(2e11)

    def test_parse_nl_new_fields(self):
        """新增字段别名（换手率/量比/股价）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        criteria, _ = parse_nl_query("量比大于2")
        assert [(f.field, f.operator.value) for f in criteria] == [("volume_ratio", ">")]

        criteria, _ = parse_nl_query("股价低于10")
        assert [(f.field, f.operator.value) for f in criteria] == [("price", "<")]

    def test_parse_nl_compound_query(self):
        """复合条件（涨幅超过5 市值大于100亿 → 两条 Filter）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        criteria, _ = parse_nl_query("涨幅超过5 市值大于100亿")
        fields = {f.field: f for f in criteria}
        assert fields["change_pct"].value == pytest.approx(5)
        assert fields["market_cap"].value == pytest.approx(1e10)

    def test_parse_nl_sort_intent(self):
        """排序意图（按涨幅排序 / 市值最大 / PE 最低）。"""
        from tradingagents.screener_engine.engine import parse_nl_query

        assert parse_nl_query("按涨幅排序")[1] == ("change_pct", False)
        assert parse_nl_query("市值最大")[1] == ("market_cap", False)
        assert parse_nl_query("PE 最低")[1] == ("pe_ratio", True)
        assert parse_nl_query("ROE>20")[1] is None  # 无排序意图

    def test_screen_natural_chinese_query(self, screener_engine, sample_stock_pool):
        """端到端：中文查询走 screen_natural（ROE大于20 ≡ ROE>20）。"""
        screener_engine._stock_pool = sample_stock_pool
        results = screener_engine.screen_natural("ROE大于20")
        tickers = [r.ticker for r in results]
        assert "600519" in tickers  # ROE=30


class TestEvaluateRow:
    """ScreenerEngine.evaluate_row — single-row filter evaluation (ticket #3).

    The HTTP service layer delegates ALL comparison logic here so the engine
    is the single evaluation authority across the codebase.
    """

    def test_numeric_operators(self, screener_engine):
        row = {"pe_ratio": 15.0}
        matches = screener_engine.evaluate_row(row, [
            Filter("pe_ratio", FilterOperator.LT, 20),
            Filter("pe_ratio", FilterOperator.GT, 20),
            Filter("pe_ratio", FilterOperator.GTE, 15),
            Filter("pe_ratio", FilterOperator.LTE, 15),
            Filter("pe_ratio", FilterOperator.EQ, 15),
        ])
        assert matches == [True, False, True, True, True]

    def test_missing_value_is_false(self, screener_engine):
        matches = screener_engine.evaluate_row({}, [
            Filter("pe_ratio", FilterOperator.LT, 20),
        ])
        assert matches == [False]

    def test_missing_value_sentinel_passes(self, screener_engine):
        """Services backfill pass-sentinels (+inf for GT/GTE) to preserve
        legacy 'missing data does not disqualify' semantics."""
        matches = screener_engine.evaluate_row(
            {"chip_profit_ratio": float("inf")},
            [Filter("chip_profit_ratio", FilterOperator.GTE, 50)],
        )
        assert matches == [True]

    def test_string_contains(self, screener_engine):
        row = {"industry": "白酒 消费 食品饮料"}
        matches = screener_engine.evaluate_row(row, [
            Filter("industry", FilterOperator.CONTAINS, "消费"),
            Filter("industry", FilterOperator.CONTAINS, "半导体"),
        ])
        assert matches == [True, False]
