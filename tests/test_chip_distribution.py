"""Unit tests for the Deep Module refactor of chip_distribution.py.

Tests:
1. `compute_chip_distribution`: pure math calculation, boundary conditions, empty data.
2. `format_chip_distribution_markdown`: rendering correctness and parity.
3. `get_chip_distribution_structured`: dual-track output.
4. `run_astock_feature("chip_distribution")`: API dispatch integration.
"""

from datetime import datetime
import numpy as np
import pandas as pd
import pytest

from tradingagents.dataflows.a_stock.chip_distribution import (
    PriceLevelChipItem,
    ChipDistributionResult,
    compute_chip_distribution,
    format_chip_distribution_markdown,
    get_chip_distribution,
    get_chip_distribution_structured,
)
from tradingagents_api.astock_features import (
    AstockFeatureRequest,
    run_astock_feature,
    _parse_chip_distribution,
)


@pytest.fixture
def sample_ohlcv_df():
    """Deterministic synthetic OHLCV dataframe over 90 days."""
    dates = pd.date_range("2026-01-01", "2026-03-31")
    n = len(dates)
    return pd.DataFrame({
        "Date": dates,
        "Open": np.linspace(10.0, 15.0, n),
        "High": np.linspace(12.0, 18.0, n),
        "Low": np.linspace(9.0, 14.0, n),
        "Close": np.linspace(11.0, 16.5, n),
        "Volume": [2000.0] * n,
    })


class TestComputeChipDistribution:
    """Test pure domain calculation of chip distribution."""

    def test_empty_or_none_df_returns_error(self):
        res_none = compute_chip_distribution(None, "2026-03-31", days=90, code="600519")
        assert res_none.error is not None
        assert "无法获取 600519 的历史数据" in res_none.error
        assert res_none.to_dict()["price_levels"] == []

        res_empty = compute_chip_distribution(pd.DataFrame(), "2026-03-31", days=90, code="600519")
        assert res_empty.error is not None

    def test_calculation_output_properties(self, sample_ohlcv_df):
        res = compute_chip_distribution(sample_ohlcv_df, "2026-03-31", days=90, code="600519")
        assert res.error is None
        assert res.current_price == 16.5
        assert res.avg_cost is not None
        assert res.profit_ratio is not None
        assert 0.0 <= res.profit_ratio <= 100.0
        assert len(res.price_levels) == 20

        # Exactly one peak bin
        peak_bins = [lvl for lvl in res.price_levels if lvl.is_peak]
        assert len(peak_bins) == 1

        # Sum of ratios is ~100%
        total_ratio = sum(lvl.ratio for lvl in res.price_levels)
        assert 98.0 <= total_ratio <= 102.0


class TestFormatParityWithLegacyParser:
    """Verify that formatting markdown produces output 100% compatible with legacy parser."""

    def test_parity_between_structured_and_parsed(self, sample_ohlcv_df):
        res = compute_chip_distribution(sample_ohlcv_df, "2026-03-31", days=90, code="600519")
        md = format_chip_distribution_markdown(res, "600519", 90)

        parsed = _parse_chip_distribution(md, "600519", "2026-03-31", {})
        structured_dict = res.to_dict()

        assert parsed["current_price"] == structured_dict["current_price"]
        assert parsed["peak_price"] == structured_dict["peak_price"]
        assert parsed["avg_cost"] == structured_dict["avg_cost"]
        assert parsed["profit_ratio"] == structured_dict["profit_ratio"]
        assert len(parsed["price_levels"]) == len(structured_dict["price_levels"])


class TestDualTrackIntegration:
    """Test API dispatch with dual-track output."""

    def test_run_astock_feature_uses_structured_dual_track(self, monkeypatch, sample_ohlcv_df):
        # Stub load_ohlcv_astock to return sample df
        from tradingagents.dataflows.a_stock import ohlcv
        monkeypatch.setattr(ohlcv, "load_ohlcv_astock", lambda code, date: sample_ohlcv_df)

        req = AstockFeatureRequest(
            feature="chip_distribution",
            ticker="600519",
            date="2026-03-31",
            params={"days": 90},
        )
        resp = run_astock_feature(req)
        assert resp.feature == "chip_distribution"
        assert resp.ticker == "600519"
        assert resp.data["current_price"] == 16.5
        assert len(resp.data["price_levels"]) == 20
        assert "## 筹码分布分析: 600519" in resp.raw_md
