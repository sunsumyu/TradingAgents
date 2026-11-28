"""Tests for margin_trading dual-track deep module and astock_features integration."""

from __future__ import annotations

import pandas as pd
import pytest

from tradingagents.dataflows.a_stock.margin_trading import (
    build_margin_detail_data,
    format_margin_detail_markdown,
    get_margin_detail,
    get_margin_detail_structured,
    build_margin_market_stat_data,
    format_margin_market_stat_markdown,
    get_margin_market_stat,
    get_margin_market_stat_structured,
    build_margin_industry_data,
    format_margin_industry_markdown,
    get_margin_industry,
    get_margin_industry_structured,
)
from tradingagents_api.astock_features import (
    _parse_margin_detail,
    _parse_margin_market_stat,
    _parse_margin_industry,
    run_astock_feature,
    AstockFeatureRequest,
)


def test_margin_detail_dual_track_and_parser_parity():
    # Construct mock raw DataFrame
    raw_df = pd.DataFrame([
        {
            "code": "601318",
            "name": "中国平安",
            "margin_balance": 358.36e8,
            "margin_buy": 10.0e8,
            "margin_repay": 10.28e8,
            "short_qty": 594.48e4,
            "short_sell": 100e4,
            "short_repay": 80e4,
        }
    ])
    structured = build_margin_detail_data(raw_df, "沪市", 1)
    assert structured["total"] == 1
    assert structured["market"] == "沪市"
    assert len(structured["items"]) == 1
    item = structured["items"][0]
    assert item["code"] == "601318"
    assert item["margin_balance"] == 358.36e8
    assert item["net_buy"] == pytest.approx(-0.28e8)
    assert item["short_qty"] == 594.48e4

    md = format_margin_detail_markdown(structured, "2026-09-02")
    assert "序号 | 证券代码 | 证券简称" in md
    assert "601318" in md
    assert "358.36亿" in md

    # Verify parser parity
    parsed = _parse_margin_detail(md, "601318", "2026-09-02", {})
    assert parsed["market"] == structured["market"]
    assert parsed["total"] == structured["total"]
    parsed_item = parsed["items"][0]
    assert parsed_item["code"] == item["code"]
    assert parsed_item["margin_balance"] == item["margin_balance"]
    assert parsed_item["net_buy"] == pytest.approx(item["net_buy"])
    assert parsed_item["short_qty"] == item["short_qty"]


def test_margin_market_stat_dual_track():
    df_agg = pd.DataFrame([
        {
            "date": "20260814",
            "margin_balance": 13549.98e8,
            "margin_buy": 500e8,
            "short_qty": 2883001415,
            "short_balance": 165.63e8,
            "total_balance": 13715.61e8,
        }
    ])
    structured = build_margin_market_stat_data(df_agg)
    assert structured["total"] == 1
    item = structured["items"][0]
    assert item["date"] == "2026-08-14"
    assert item["margin_balance"] == 13549.98e8
    assert item["short_qty"] == 2883001415

    md = format_margin_market_stat_markdown(structured, "全市场")
    assert "2026-08-14" in md
    assert "13549.98亿" in md

    parsed = _parse_margin_market_stat(md, "", "2026-08-14", {})
    assert parsed["total"] == 1
    assert parsed["items"][0]["date"] == "2026-08-14"
    assert parsed["items"][0]["margin_balance"] == 13549.98e8
    assert parsed["items"][0]["short_qty"] == 2883001415


def test_margin_industry_dual_track():
    top_rows = [
        {
            "BOARD_NAME": "半导体",
            "FIN_BALANCE": 2531.76e8,
            "LOAN_BALANCE": 15.21e8,
            "MARGIN_BALANCE": 2546.97e8,
            "FIN_BALANCE_RATIO": 3.26,
        }
    ]
    structured = build_margin_industry_data(
        top_rows=top_rows,
        board_type_label="行业",
        latest_date="2026-09-29",
        total_count=1,
        total_fin=2531.76e8,
    )
    assert structured["total"] == 1
    assert structured["board_type"] == "行业"
    item = structured["items"][0]
    assert item["name"] == "半导体"
    assert item["margin_balance"] == 2531.76e8
    assert item["margin_ratio_pct"] == 100.0

    md = format_margin_industry_markdown(
        structured,
        report_name="RPTA_WEB_BKJYMXN",
        latest_date="2026-09-29",
        day_count=1,
        label="行业",
    )
    assert "半导体" in md
    assert "2531.76" in md

    parsed = _parse_margin_industry(md, "", "2026-09-29", {})
    assert parsed["total"] == 1
    assert parsed["board_type"] == "行业"
    assert parsed["items"][0]["name"] == "半导体"
    assert parsed["items"][0]["margin_balance"] == pytest.approx(2531.76e8)


def test_run_astock_feature_margin_integration(monkeypatch):
    # Mock data source
    mock_structured = {
        "items": [
            {
                "code": "600000",
                "name": "浦发银行",
                "margin_balance": 100e8,
                "margin_buy": 5e8,
                "margin_repay": 4e8,
                "net_buy": 1e8,
                "short_qty": 50e4,
                "short_sell": 10e4,
                "short_repay": 8e4,
                "net_short": 2e4,
            }
        ],
        "total": 1,
        "market": "沪市",
    }
    mock_md = "# 融资融券明细\n\n测试Markdown文本"

    from tradingagents.dataflows.a_stock import margin_trading

    monkeypatch.setattr(
        margin_trading,
        "get_margin_detail_structured",
        lambda *args, **kwargs: (mock_structured, mock_md),
    )

    req = AstockFeatureRequest(feature="margin_detail", ticker="sh600000", date="2099-12-31")
    resp = run_astock_feature(req)
    assert resp.feature == "margin_detail"
    assert resp.ticker == "sh600000"
    assert resp.data == mock_structured
    assert resp.raw_md == mock_md
