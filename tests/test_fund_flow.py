"""Unit tests for the Deep Module refactor of fund_flow in eastmoney.py and fetchers.py.

Tests:
1. `get_fund_flow_structured`: structured dict output and Markdown formatting.
2. `fetch_fund_flow_data`: chart engine consumes structured data directly without regex.
"""

from unittest.mock import MagicMock
import pytest

from tradingagents.dataflows.a_stock.eastmoney import (
    get_fund_flow,
    get_fund_flow_structured,
)
from tradingagents_api.chart_data.fetchers import fetch_fund_flow_data


class TestFundFlowDualTrack:
    """Test individual stock fund flow dual-track implementation."""

    def test_structured_output_fields(self, monkeypatch):
        from tradingagents.dataflows.a_stock import eastmoney

        # Mock _em_get to return synthetic klines
        mock_resp_hist = MagicMock()
        mock_resp_hist.json.return_value = {
            "data": {
                "klines": [
                    "2026-08-24,12000000,1000000,3000000,8000000,4000000,0.5",
                    "2026-08-25,-5000000,1500000,2000000,-3000000,-2000000,-0.2",
                    "2026-08-26,20000000,-2000000,-1000000,15000000,5000000,1.2",
                ]
            }
        }
        monkeypatch.setattr(eastmoney, "_em_get", lambda url, **kwargs: mock_resp_hist)
        monkeypatch.setattr(eastmoney, "is_historical", lambda d: True)

        structured, md = get_fund_flow_structured("600519", "2026-08-26", include_history=True)

        assert structured["dates"] == ["2026-08-24", "2026-08-25", "2026-08-26"]
        assert structured["mainForce"] == [1200.0, -500.0, 2000.0]
        assert structured["retail"] == [400.0, 350.0, -300.0]
        assert "# Fund Flow for 600519" in md
        assert "main=1200" in md

    def test_fetch_fund_flow_data_uses_structured_dual_track(self, monkeypatch):
        import tradingagents.dataflows.a_stock as a_stock

        monkeypatch.setattr(
            a_stock,
            "get_fund_flow_structured",
            lambda ticker, date, *args, **kwargs: (
                {
                    "dates": ["2026-08-25", "2026-08-26"],
                    "mainForce": [-500.0, 2000.0],
                    "retail": [350.0, -300.0],
                },
                "md",
            ),
        )
        monkeypatch.setattr(
            a_stock,
            "get_northbound_flow_structured",
            lambda date, *args, **kwargs: (
                {
                    "history": [
                        {"date": "2026-08-25", "hgt": 10.0, "sgt": 5.0},
                        {"date": "2026-08-26", "hgt": -2.0, "sgt": 12.0},
                    ]
                },
                "md",
            ),
        )

        res = fetch_fund_flow_data("600519", "2026-08-26")
        assert res is not None
        assert res["dates"] == ["2026-08-25", "2026-08-26"]
        assert res["mainForce"] == [-500.0, 2000.0]
        assert res["retail"] == [350.0, -300.0]
        assert res["northbound"] == [15.0, 10.0]
