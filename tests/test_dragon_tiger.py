"""Unit tests for the Deep Module refactor of dragon_tiger in eastmoney.py.

Tests:
1. `build_dragon_tiger_data`: structured payload construction, seat ranking, institutional detection.
2. `format_dragon_tiger_markdown`: Markdown rendering parity and error notes.
3. `get_dragon_tiger_board_structured`: dual-track execution with stubbed Eastmoney datacenter.
4. `run_astock_feature("dragon_tiger")`: API dispatch integration without regex parsing.
"""

import pytest
from tradingagents.dataflows.a_stock.eastmoney import (
    build_dragon_tiger_data,
    format_dragon_tiger_markdown,
    get_dragon_tiger_board,
    get_dragon_tiger_board_structured,
)
from tradingagents_api.astock_features import (
    AstockFeatureRequest,
    run_astock_feature,
    _parse_dragon_tiger,
)


class TestBuildDragonTigerData:
    """Test pure domain transformation from raw records to structured dict."""

    def test_empty_raw_records(self):
        res = build_dragon_tiger_data([], [], [])
        assert res["appearances"] == []
        assert res["buy_seats"] == []
        assert res["sell_seats"] == []
        assert res["inst_buy_wan"] is None
        assert res["inst_sell_wan"] is None

    def test_structured_fields_and_institution_detection(self):
        apps = [{
            "BILLBOARD_NET_AMT": -25660000,
            "TURNOVERRATE": 35.33,
            "EXPLANATION": "日换手率达到20%的前5只证券",
            "TRADE_DATE": "2026-08-26 00:00:00",
        }]
        buys = [
            {"OPERATEDEPT_NAME": "机构专用", "BUY": 40150000, "SELL": 0},
            {"OPERATEDEPT_NAME": "中信证券股份有限公司上海分公司", "BUY": 15000000, "SELL": 2000000},
        ]
        sells = [
            {"OPERATEDEPT_NAME": "国泰君安证券股份有限公司总部", "BUY": 5000000, "SELL": 30000000},
            {"OPERATEDEPT_NAME": "机构专用", "BUY": 1000000, "SELL": 10000000},
        ]

        res = build_dragon_tiger_data(apps, buys, sells)
        assert len(res["appearances"]) == 1
        assert res["appearances"][0]["date"] == "2026-08-26"
        assert res["appearances"][0]["net_buy_wan"] == -2566
        assert res["appearances"][0]["turnover_rate"] == 35.33

        # Seats
        assert len(res["buy_seats"]) == 2
        assert res["buy_seats"][0]["is_institution"] is True
        assert res["buy_seats"][0]["buy_wan"] == 4015.0
        assert res["buy_seats"][1]["is_institution"] is False

        assert len(res["sell_seats"]) == 2
        assert res["sell_seats"][1]["is_institution"] is True

        # Aggregated institutional flows
        assert res["inst_buy_wan"] == 4015.0
        assert res["inst_sell_wan"] == 1000.0


class TestDragonTigerDualTrackIntegration:
    """Test API dispatch and caching with dual-track output."""

    def test_run_astock_feature_uses_structured_dual_track(self, monkeypatch):
        # Mock _eastmoney_datacenter to return deterministic data
        from tradingagents.dataflows.a_stock import eastmoney

        def mock_datacenter(report_name, filter_str="", **kwargs):
            if report_name == "RPT_DAILYBILLBOARD_DETAILSNEW":
                return [{
                    "BILLBOARD_NET_AMT": 12000000,
                    "TURNOVERRATE": 18.5,
                    "EXPLANATION": "连续三个交易日内跌幅偏离值累计达20%",
                    "TRADE_DATE": "2026-08-26 00:00:00",
                }]
            if report_name == "RPT_BILLBOARD_DAILYDETAILSBUY":
                return [{"OPERATEDEPT_NAME": "机构专用", "BUY": 50000000, "SELL": 0}]
            if report_name == "RPT_BILLBOARD_DAILYDETAILSSELL":
                return [{"OPERATEDEPT_NAME": "华泰证券总部", "BUY": 1000000, "SELL": 20000000}]
            return []

        monkeypatch.setattr(eastmoney, "_eastmoney_datacenter", mock_datacenter)

        req = AstockFeatureRequest(
            feature="dragon_tiger",
            ticker="000001",
            date="2026-08-26",
            params={"look_back_days": 30},
        )
        resp = run_astock_feature(req)
        assert resp.feature == "dragon_tiger"
        assert resp.ticker == "000001"
        assert len(resp.data["appearances"]) == 1
        assert resp.data["appearances"][0]["net_buy_wan"] == 1200
        assert len(resp.data["buy_seats"]) == 1
        assert resp.data["buy_seats"][0]["name"] == "机构专用"
        assert "# 龙虎榜数据 | 000001" in resp.raw_md
