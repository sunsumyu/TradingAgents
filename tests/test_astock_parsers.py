"""Snapshot tests for Phase 5 astock_features parsers.

Each test feeds a realistic markdown sample (matching the format produced by
the backend data-fetching functions) into a parser and asserts the resulting
structured dict.  This catches both regressions from a_stock.py format changes
and parser logic bugs.
"""

import pytest

from tradingagents_api.astock_features import (
    FEATURE_TABLE,
    _parse_analyst_rating,
    _parse_block_trade_detail,
    _parse_block_trade_industry,
    _parse_block_trade_market_stat,
    _parse_board_fund_flow,
    _parse_board_fund_flow_hist,
    _parse_buyback,
    _parse_chip_distribution,
    _parse_cn_quantity,
    _parse_company_name_changes,
    _parse_concept_blocks,
    _parse_concerted_action,
    _parse_consensus_estimate,
    _parse_convert_bond_list,
    _parse_core_themes,
    _parse_disclosure_appoint,
    _parse_dividend_bonus,
    _parse_dragon_tiger,
    _parse_earnings_express,
    _parse_earnings_forecast,
    _parse_earnings_report,
    _parse_executive_hold,
    _parse_financial_csv,
    _parse_free_holders,
    _parse_fund_announcement,
    _parse_fund_open_info,
    _parse_fund_purchase,
    _parse_fund_scale,
    _parse_futures_position,
    _parse_goodwill_industry,
    _parse_goodwill_market,
    _parse_goodwill_predict,
    _parse_goodwill_stock,
    _parse_hk_ipo,
    _parse_holder_change_rank,
    _parse_holder_change_summary,
    _parse_holder_increase,
    _parse_holder_num,
    _parse_holder_num_rank,
    _parse_hot_stocks,
    _parse_hsgt_flow,
    _parse_hsgt_hold,
    _parse_index_constituents,
    _parse_industry_chain_categories,
    _parse_industry_chain_chains,
    _parse_industry_chain_overview,
    _parse_industry_commodity,
    _parse_industry_comparison,
    _parse_industry_data_overview,
    _parse_industry_detail,
    _parse_industry_list,
    _parse_insider_chart,
    _parse_insider_transactions,
    _parse_inst_hold_rank,
    _parse_institutional_hold,
    _parse_investment_calendar,
    _parse_ipo_declaration,
    _parse_ipo_listing,
    _parse_ipo_yield,
    _parse_lending_detail,
    _parse_lending_monthly,
    _parse_lending_rate,
    _parse_lhb_org_daily,
    _parse_lhb_org_seat,
    _parse_lhb_seat_daily,
    _parse_lhb_seat_return,
    _parse_lhb_seat_statistic,
    _parse_lhb_stock_statistic,
    _parse_limit_pool,
    _parse_lockup_expiry,
    _parse_macro_boom_index,
    _parse_macro_consumer_confidence,
    _parse_macro_cpi,
    _parse_macro_credit,
    _parse_macro_customs,
    _parse_macro_fdi,
    _parse_macro_fiscal_income,
    _parse_macro_forex_deposit,
    _parse_macro_forex_loan,
    _parse_macro_gdp,
    _parse_macro_goods_index,
    _parse_macro_house_price,
    _parse_macro_industrial,
    _parse_macro_investment,
    _parse_macro_lpr,
    _parse_macro_oil_adjust,
    _parse_macro_oil_price,
    _parse_macro_overview,
    _parse_macro_pmi,
    _parse_macro_ppi,
    _parse_macro_reserves,
    _parse_macro_retail,
    _parse_macro_rrr,
    _parse_macro_supply,
    _parse_macro_tax,
    _parse_macro_treasury_yield,
    _parse_major_contract,
    _parse_margin_board_interval,
    _parse_margin_detail,
    _parse_margin_industry,
    _parse_margin_market_hist,
    _parse_margin_market_stat,
    _parse_margin_stock_hist,
    _parse_market_fund_flow_hist,
    _parse_market_statistics,
    _parse_mna_activity,
    _parse_national_hold,
    _parse_northbound,
    _parse_option_billboard,
    _parse_org_survey,
    _parse_pledge_industry,
    _parse_pledge_market,
    _parse_pledge_stock,
    _parse_profit_forecast,
    _parse_related_trade,
    _parse_research_reports,
    _parse_rights_issue,
    _parse_seat_activity,
    _parse_seo_detail,
    _parse_share_lift,
    _parse_shareholder_meeting,
    _parse_st_changes,
    _parse_stock_activity,
    _parse_stock_comment,
    _parse_stock_fund_flow_hist,
    _parse_stock_fund_flow_rank,
    _parse_stock_info_panel,
    _parse_stock_investment,
    _parse_stock_notices,
    _parse_stock_trade_statistic,
    _parse_survey_interaction,
    _parse_suspend_resume,
    _parse_tick_big_trades,
    _parse_top_holders,
    _parse_valuation_analysis,
    _parse_wealth_mgmt,
    _parse_wealth_mgmt_stat,
    _passthrough_parser,
)

TICKER = "600519"
DATE = "2026-08-26"


# ── Fixture markdown samples ─────────────────────────────────────────────────

CHIP_MD = """\
# 筹码分布 | 600519 | 2026-08-26
当前价: 1302.80
筹码峰值价: 1285.00
平均成本: 1270.50
获利盘比例: 56.3%
     1200.00 |   1.2% | ██
     1220.00 |   2.5% | ████
     1240.00 |   4.1% | ██████
     1260.00 |   8.3% | ████████████
     1280.00 |  15.7% | ████████████████████████[ ◄ 峰值]
     1300.00 |  12.1% | ██████████████████
     1320.00 |   9.8% | ███████████████
     1340.00 |   6.2% | █████████
     1360.00 |   3.5% | █████
"""

DRAGON_MD = """\
# 龙虎榜数据 | 002172 | 2026-08-26 (近30日)

## 上榜记录 (2 次)
日期 | 原因 | 净买入(万) | 换手率
  2026-08-26 | 日换手率达到20%的前5只证券 | -2566 | 35.33%
  2026-08-20 | 日涨幅偏离值达到7%的前5只证券 | 12906 | 26.36%

## 最近上榜席位明细 (2026-08-26)

### 买入席位 TOP5
营业部 | 买入(万) | 卖出(万) | 净额(万)
  国新证券北京分公司 | 4015 | 0 | 4015
  机构专用 | 1843 | 3012 | -1169

### 卖出席位 TOP5
营业部 | 买入(万) | 卖出(万) | 净额(万)
  国泰海通三亚迎宾路 | 1 | 7545 | -7544
  机构专用 | 1470 | 1907 | -437

## 机构动向
  机构买入 3385 万 | 卖出 8805 万 | 净额 -5420 万
"""

NORTHBOUND_MD = """\
# 北向资金流向 (2026-08-26)

Close: HGT(沪股通)=-9.28亿 SGT(深股通)=379.75亿 Total=370.47亿

## 近20日历史
日期 | HGT | SGT
  2026-08-12: HGT=-5.12 SGT=120.35
  2026-08-13: HGT=-8.44 SGT=95.20
  2026-08-14: HGT=-3.21 SGT=150.80
"""

CONCEPT_MD = """\
# 概念板块 | 600519 | 2026-08-26

Concept tags: 白酒 / 贵州板块 / 央企改革

## 行业
  白酒(申万二级): +1.23%
  食品饮料(申万一级): +0.85%

## 概念
  央企改革: -0.12%
  白酒概念: +1.05%

## 地域
  贵州板块: +0.56%
"""

PROFIT_MD = """\
# 盈利预测 | 600519 | 2026-08-26
# Source: 同花顺一致预期

FY2026.0: EPS=67.88 (range 64.78~77.85), analysts=49
FY2027.0: EPS=71.83 (range 67.23~84.02), analysts=48

Current: price = 1302.8, PE(TTM) = 20.0
Forward PE (FY2026.0): 19.2x
PEG: 3.30
"""

LOCKUP_MD = """\
# 限售解禁日历 | 002172 | 2026-08-26

## 个股解禁记录 (共 3 批)
解禁时间 | 类型 | 解禁数量 | 占比
  2019-06-19 | 定增限售 | 5000000 | 0.0906
  2018-07-17 | 股权激励 | 10000000 | 0.1754
  2017-11-06 | 首发原始 | 2000000 | 0.0199

未来 90 天无待解禁。
"""

HOT_MD = """\
# Hot Stocks with Topic Attribution (2026-08-26)
# Total: 3

  600519 贵州茅台: +1.23% 换手0.5% 成交额150000 大单净量2.1 | 白酒+消费
  000858 五粮液: -0.5% 换手0.8% 成交额80000 大单净量1.5 | 白酒+国企改革
  002304 洋河股份: +0.8% 换手1.2% 成交额50000 大单净量0.9 | 白酒+消费升级
"""


# ── Tests ────────────────────────────────────────────────────────────────────

class TestPassthroughParser:
    def test_returns_empty_dict(self):
        result = _passthrough_parser("any markdown", TICKER, DATE, {})
        assert result == {}

    def test_ignores_all_args(self):
        result = _passthrough_parser("", "", "", {"key": "val"})
        assert result == {}


class TestChipDistribution:
    def test_parses_header_fields(self):
        result = _parse_chip_distribution(CHIP_MD, TICKER, DATE, {})
        assert result["current_price"] == pytest.approx(1302.80)
        assert result["peak_price"] == pytest.approx(1285.00)
        assert result["avg_cost"] == pytest.approx(1270.50)
        assert result["profit_ratio"] == pytest.approx(56.3)

    def test_parses_price_levels(self):
        result = _parse_chip_distribution(CHIP_MD, TICKER, DATE, {})
        levels = result["price_levels"]
        assert len(levels) == 9
        # Peak level marked
        peak = [lv for lv in levels if lv.get("is_peak")]
        assert len(peak) == 1
        assert peak[0]["price"] == pytest.approx(1280.00)

    def test_empty_on_error_text(self):
        result = _parse_chip_distribution("筹码分布查询失败: timeout", TICKER, DATE, {})
        assert result["price_levels"] == []


class TestDragonTiger:
    def test_parses_appearances(self):
        result = _parse_dragon_tiger(DRAGON_MD, TICKER, DATE, {})
        apps = result["appearances"]
        assert len(apps) == 2
        assert apps[0]["date"] == "2026-08-26"
        assert apps[0]["net_buy_wan"] == pytest.approx(-2566)

    def test_parses_seats(self):
        result = _parse_dragon_tiger(DRAGON_MD, TICKER, DATE, {})
        assert len(result["buy_seats"]) == 2
        assert len(result["sell_seats"]) == 2
        # Institution detection
        inst_buys = [s for s in result["buy_seats"] if s["is_institution"]]
        assert len(inst_buys) == 1

    def test_parses_institution_flow(self):
        result = _parse_dragon_tiger(DRAGON_MD, TICKER, DATE, {})
        assert result["inst_buy_wan"] == pytest.approx(3385)
        assert result["inst_sell_wan"] == pytest.approx(8805)

    def test_empty_on_no_board_text(self):
        md = "近30日未上龙虎榜"
        result = _parse_dragon_tiger(md, TICKER, DATE, {})
        assert result["appearances"] == []


class TestNorthbound:
    def test_parses_daily_flow(self):
        result = _parse_northbound(NORTHBOUND_MD, TICKER, DATE, {})
        assert result["hgt_net_inflow"] == pytest.approx(-9.28)
        assert result["sgt_net_inflow"] == pytest.approx(379.75)

    def test_parses_history(self):
        result = _parse_northbound(NORTHBOUND_MD, TICKER, DATE, {})
        hist = result["history"]
        assert len(hist) == 3
        assert hist[0]["date"] == "2026-08-12"
        assert hist[0]["hgt"] == pytest.approx(-5.12)
        assert hist[0]["sgt"] == pytest.approx(120.35)


class TestConceptBlocks:
    def test_parses_concepts(self):
        result = _parse_concept_blocks(CONCEPT_MD, TICKER, DATE, {})
        assert result["concepts"] == ["白酒", "贵州板块", "央企改革"]

    def test_parses_blocks(self):
        result = _parse_concept_blocks(CONCEPT_MD, TICKER, DATE, {})
        blocks = result["blocks"]
        assert len(blocks) == 5
        baijiu = next(b for b in blocks if b["name"] == "白酒")
        assert baijiu["change_pct"] == pytest.approx(1.23)
        assert baijiu["category"] == "行业"
        assert baijiu["note"] == "申万二级"


class TestProfitForecast:
    def test_parses_years(self):
        result = _parse_profit_forecast(PROFIT_MD, TICKER, DATE, {})
        years = result["years"]
        assert len(years) == 2
        assert years[0]["year"] == "2026"
        assert years[0]["mean_eps"] == pytest.approx(67.88)
        assert years[0]["analysts"] == 49

    def test_parses_valuation(self):
        result = _parse_profit_forecast(PROFIT_MD, TICKER, DATE, {})
        assert result["current_price"] == pytest.approx(1302.8)
        assert result["pe_ttm"] == pytest.approx(20.0)
        assert result["forward_pe"] == pytest.approx(19.2)
        assert result["peg"] == pytest.approx(3.30)


class TestLockupExpiry:
    def test_parses_batches(self):
        result = _parse_lockup_expiry(LOCKUP_MD, TICKER, DATE, {})
        assert len(result["batches"]) == 3
        assert result["batches"][0]["date"] == "2019-06-19"
        assert result["batches"][0]["shares_type"] == "定增限售"
        assert result["batches"][0]["ratio"] == pytest.approx(0.0906)

    def test_no_future_lockup(self):
        result = _parse_lockup_expiry(LOCKUP_MD, TICKER, DATE, {})
        assert result["has_future"] is False
        assert len(result["future_batches"]) == 0

    def test_with_future_lockup(self):
        md = LOCKUP_MD.replace(
            "未来 90 天无待解禁。",
            "未来 90 天待解禁：\n解禁时间 | 类型 | 解禁数量 | 占比\n  2026-09-15 | 股权激励 | 3000000 | 0.05",
        )
        result = _parse_lockup_expiry(md, TICKER, DATE, {})
        assert result["has_future"] is True
        assert len(result["future_batches"]) == 1
        assert result["future_batches"][0]["date"] == "2026-09-15"


class TestHotStocks:
    def test_parses_items(self):
        result = _parse_hot_stocks(HOT_MD, TICKER, DATE, {})
        items = result["items"]
        assert len(items) == 3
        assert items[0]["ticker"] == "600519"
        assert items[0]["name"] == "贵州茅台"
        assert items[0]["change_pct"] == pytest.approx(1.23)
        assert items[0]["turnover_rate"] == pytest.approx(0.5)
        assert items[0]["volume_wan"] == pytest.approx(150000)
        assert items[0]["net_flow_wan"] == pytest.approx(2.1)
        assert items[0]["topics"] == "白酒+消费"

    def test_total_from_header(self):
        result = _parse_hot_stocks(HOT_MD, TICKER, DATE, {})
        # Header says 3, but if not parsed, falls back to len(items)
        assert result["total"] >= 3

    def test_empty_on_no_data(self):
        result = _parse_hot_stocks("# Hot Stocks\n# 共 0 只", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Financial CSV fixtures ────────────────────────────────────────────────

BALANCE_SHEET_MD = """\
# Balance Sheet for 600519 (A-stock, quarterly)
# Data source: sina direct HTTP
# Data retrieved on: 2026-08-26 14:30:00
报告日,资产合计,负债合计,股东权益合计
2026-06-30,312456789.00,123456789.00,189000000.00
2026-03-31,305000000.00,120000000.00,185000000.00
2025-12-31,298000000.00,118000000.00,180000000.00
"""

INCOME_STATEMENT_MD = """\
# Income Statement for 600519 (A-stock, quarterly)
# Data source: sina direct HTTP
报告日,营业收入,营业成本,净利润
2026-06-30,789000000.00,234000000.00,356000000.00
2026-03-31,380000000.00,115000000.00,168000000.00
"""

CASHFLOW_MD = """\
# Cashflow for 600519 (A-stock, quarterly)
# Data source: sina direct HTTP
报告日,经营活动产生的现金流量净额,投资活动产生的现金流量净额,筹资活动产生的现金流量净额
2026-06-30,123000000.00,-45000000.00,-30000000.00
2026-03-31,56000000.00,-20000000.00,-15000000.00
2025-12-31,210000000.00,-80000000.00,-60000000.00
"""


# ── Tests ────────────────────────────────────────────────────────────────────

class TestParseFinancialCSV:
    def test_balance_sheet_structure(self):
        result = _parse_financial_csv(BALANCE_SHEET_MD, TICKER, DATE, {})
        assert result["periods"] == ["2026-06-30", "2026-03-31", "2025-12-31"]
        assert result["columns"] == ["资产合计", "负债合计", "股东权益合计"]

    def test_balance_sheet_values(self):
        result = _parse_financial_csv(BALANCE_SHEET_MD, TICKER, DATE, {})
        assert result["items"]["资产合计"][0] == pytest.approx(312456789.00)
        assert result["items"]["负债合计"][2] == pytest.approx(118000000.00)
        assert result["items"]["股东权益合计"][1] == pytest.approx(185000000.00)

    def test_income_statement(self):
        result = _parse_financial_csv(INCOME_STATEMENT_MD, TICKER, DATE, {})
        assert len(result["periods"]) == 2
        assert "营业收入" in result["columns"]
        assert result["items"]["净利润"][0] == pytest.approx(356000000.00)

    def test_cashflow(self):
        result = _parse_financial_csv(CASHFLOW_MD, TICKER, DATE, {})
        assert len(result["periods"]) == 3
        assert result["items"]["经营活动产生的现金流量净额"][0] == pytest.approx(123000000.00)
        assert result["items"]["投资活动产生的现金流量净额"][0] == pytest.approx(-45000000.00)

    def test_empty_string(self):
        result = _parse_financial_csv("", TICKER, DATE, {})
        assert result == {"periods": [], "columns": [], "items": {}}

    def test_no_report_date_column(self):
        md = "col1,col2\n1,2\n"
        result = _parse_financial_csv(md, TICKER, DATE, {})
        assert result == {"periods": [], "columns": [], "items": {}}

    def test_comments_skipped(self):
        result = _parse_financial_csv(BALANCE_SHEET_MD, TICKER, DATE, {})
        # Should not include comment lines in periods
        assert all(p.startswith("20") for p in result["periods"])


# ── Industry comparison fixtures ──────────────────────────────────────────

INDUSTRY_MD = """\
# 行业横向对比 | 600519 | 2026-08-26
## 全行业表现 (东财 5 个行业)
排名 | 行业 | 涨跌幅 | 上涨 | 下跌 | 领涨股
  1. 白酒 | +2.35% | 12 | 3 | 贵州茅台
  2. 食品饮料 | +1.20% | 18 | 5 | 伊利股份
  3. 银行 | +0.50% | 20 | 8 | 招商银行
  4. 房地产 | -0.80% | 5 | 25 | 万科A
  5. 煤炭 | -1.50% | 2 | 30 | 中国神华
"""


# ── Insider transactions fixtures ─────────────────────────────────────────

INSIDER_MD = """\
# Shareholder Research for 600519 (A-stock)
# Note: A-stock equivalent of insider transactions
# Data source: mootdx F10
# Data retrieved on: 2026-08-26 14:30:00

【1.股东结构】
截止日期: 2026-06-30
股东人数: 75000
人均持股: 2150股

【2.十大流通股东】
贵州茅台集团 | 61.99% | 国有
香港中央结算 | 7.23% | 外资

【4.股东变化】
2026-06-30 增持 机构专用 50万股
2026-03-31 减持 香港中央结算 20万股
"""


# ── Tests ────────────────────────────────────────────────────────────────────

class TestParseIndustryComparison:
    def test_parses_rankings(self):
        result = _parse_industry_comparison(INDUSTRY_MD, TICKER, DATE, {})
        rankings = result["rankings"]
        assert len(rankings) == 5

    def test_first_ranking(self):
        result = _parse_industry_comparison(INDUSTRY_MD, TICKER, DATE, {})
        first = result["rankings"][0]
        assert first["rank"] == 1
        assert first["name"] == "白酒"
        assert first["change_pct"] == pytest.approx(2.35)
        assert first["up_count"] == 12
        assert first["down_count"] == 3
        assert first["leader"] == "贵州茅台"

    def test_negative_change(self):
        result = _parse_industry_comparison(INDUSTRY_MD, TICKER, DATE, {})
        coal = next(r for r in result["rankings"] if r["name"] == "煤炭")
        assert coal["change_pct"] == pytest.approx(-1.50)

    def test_empty(self):
        result = _parse_industry_comparison("", TICKER, DATE, {})
        assert result["rankings"] == []

    def test_no_match_lines(self):
        result = _parse_industry_comparison("# header\nsome random text\n", TICKER, DATE, {})
        assert result["rankings"] == []


class TestParseInsiderTransactions:
    def test_parses_sections(self):
        result = _parse_insider_transactions(INSIDER_MD, TICKER, DATE, {})
        sections = result["sections"]
        assert len(sections) == 3
        titles = [s["title"] for s in sections]
        assert "1.股东结构" in titles
        assert "2.十大流通股东" in titles
        assert "4.股东变化" in titles

    def test_section_content_not_empty(self):
        result = _parse_insider_transactions(INSIDER_MD, TICKER, DATE, {})
        for s in result["sections"]:
            assert len(s["content"]) > 0

    def test_raw_text_preserved(self):
        result = _parse_insider_transactions(INSIDER_MD, TICKER, DATE, {})
        assert "Shareholder Research" in result["raw_text"]

    def test_empty(self):
        result = _parse_insider_transactions("", TICKER, DATE, {})
        assert result["sections"] == []
        assert result["raw_text"] == ""

    def test_no_sections_text(self):
        result = _parse_insider_transactions("just plain text\nno sections\n", TICKER, DATE, {})
        assert result["sections"] == []
        assert "plain text" in result["raw_text"]


# ── Phase 9 fixture markdown ─────────────────────────────────────────────────

BLOCK_DETAIL_MD = """\
# 个股大宗交易

日期: 2026-09-03

共 2 条记录
序号 | 证券代码 | 证券简称 | 成交价 | 收盘价 | 溢折价率(%) | 成交额(万) | 成交量(万) | 买方营业部 | 卖方营业部
  1 | 600519 | 贵州茅台 | 1850.00 | 1855.00 | -0.27 | 5000.00 | 27.03 | 中信证券北京 | 华泰证券上海
  2 | 000858 | 五粮液 | 145.50 | 146.00 | -0.34 | 3000.00 | 206.19 | 国泰君安深圳 | 招商证券广州
"""

BLOCK_INDUSTRY_MD = """\
# 大宗交易活跃股统计

统计月度: 2026-10

共 3 只证券
序号 | 证券代码 | 证券简称 | 最新价 | 涨跌幅(%) | 最近上榜日 | 上榜次数 | 溢价次数 | 折价次数 | 总成交额(万) | 折溢率(%)
  1 | 301358 | 湖南裕能 | 52.32 | 2.19 | 2026-10-09 | 174 | 0 | 171 | 88636.29 | -0.12
  2 | 002558 | 巨人网络 | 23.60 | -3.00 | 2026-09-23 | 149 | 0 | 147 | 91438.22 | -0.08
  3 | 603256 | 宏和科技 | 138.23 | 5.79 | 2026-09-15 | 140 | 0 | 132 | 129730.12 | -0.12
"""

BLOCK_MARKET_STAT_MD = """\
# 大盘大宗交易统计

统计月度: 2026-09

共 2 个交易日
日期 | 溢折价率(%) | 成交金额(万) | 成交次数
  2026-09-01 | -1.50 | 50000.00 | 45
  2026-09-02 | -0.80 | 48000.00 | 42
"""

DIVIDEND_MD = """\
# 增发送配

数据日期: 2026-09-04

共 2 条记录
序号 | 证券代码 | 证券简称 | 送股 | 转股 | 送转总数 | 派息(元) | 收益 | 净资产 | 公积金 | 未分配利润 | 预案公告日 | 股权登记日 | 除权除息日 | 方案进度
  1 | 600519 | 贵州茅台 | 0 | 0 | 0 | 23.882 | 12.50 | 15.20 | 2.10 | 8.50 | 2026-03-29 | 2026-06-15 | 2026-06-16 | 已实施
  2 | 000858 | 五粮液 | 0 | 0 | 0 | 10.50 | 5.80 | 9.30 | 1.50 | 6.20 | 2026-04-15 | 2026-07-10 | 2026-07-11 | 预案
"""

EARNINGS_FC_MD = """\
# 业绩预告

数据日期: 2026-09-30

共 2 条记录
序号 | 证券代码 | 证券简称 | 报告期 | 预告类型 | 预告内容 | 预告日期
  1 | 600519 | 贵州茅台 | 2026-09-30 | 业绩预增 | 预计净利润同比增长15%-20% | 2026-10-15
  2 | 000858 | 五粮液 | 2026-09-30 | 业绩预增 | 预计净利润同比增长10%-15% | 2026-10-12
"""

EARNINGS_EX_MD = """\
# 业绩快报

数据日期: 2026-09-30

共 1 条记录
序号 | 证券代码 | 证券简称 | 报告期 | 预告类型 | 预告内容 | 预告日期
  1 | 600519 | 贵州茅台 | 2026-09-30 | 业绩预增 | 预计净利润同比增长15%-20% | 2026-10-15
"""

ANALYST_MD = """\
# 价值分析 - 个股投资评级

数据日期: 2026-10-12
统计周期: 一月内

共 2 条记录
序号 | 证券代码 | 证券简称 | 研报数 | 综合评级 | 买入 | 增持 | 中性 | 减持 | 卖出 | 2025预测EPS | 2026预测EPS | 2027预测EPS | 2028预测EPS
  1 | 600519 | 贵州茅台 | 43.00 | 买入 | 34.00 | 9.00 | 0.00 | 0.00 | 0.00 | 65.85 | 67.25 | 71.13 | 75.18
  2 | 000858 | 五粮液 | 21.00 | 买入 | 15.00 | 6.00 | 0.00 | 0.00 | 0.00 | 8.20 | 8.90 | 9.60 | 10.40
"""

INST_HOLD_MD = """\
# 机构持股

数据日期: 2026-09-30

报告期: 2026-09-30

共 2 条记录
序号 | 证券代码 | 证券简称 | 股东名称 | 股东类型 | 持股数量 | 数量变化 | 数量变化比例 | 持股变动 | 流通市值
  1 | 600519 | 贵州茅台 | 香港中央结算有限公司 | 其它 | 486007100 | 0 | 0.0011 | 不变 | 1516342152
  2 | 000858 | 五粮液 | 中国证券金融股份有限公司 | 机构 | 18350000 | 2120000 | 0.1039 | 增加 | 57252000
"""


class TestParseBlockTradeDetail:
    def test_parses_rows(self):
        result = _parse_block_trade_detail(BLOCK_DETAIL_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_block_trade_detail(BLOCK_DETAIL_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["price"] == 1850.00
        assert row["close"] == 1855.00
        assert row["premium_pct"] == -0.27
        assert row["amount_wan"] == 5000.00
        assert row["volume_wan"] == 27.03
        assert row["buyer"] == "中信证券北京"
        assert row["seller"] == "华泰证券上海"

    def test_empty(self):
        result = _parse_block_trade_detail("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseBlockTradeIndustry:
    def test_parses_rows(self):
        result = _parse_block_trade_industry(BLOCK_INDUSTRY_MD, TICKER, DATE, {})
        assert result["total"] == 3
        assert len(result["items"]) == 3

    def test_first_row_fields(self):
        result = _parse_block_trade_industry(BLOCK_INDUSTRY_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "301358"
        assert row["name"] == "湖南裕能"
        assert row["price"] == 52.32
        assert row["change_pct"] == 2.19
        assert row["last_date"] == "2026-10-09"
        assert row["times"] == 174
        assert row["premium_times"] == 0
        assert row["discount_times"] == 171
        assert row["amount_wan"] == 88636.29
        assert row["premium_pct"] == -0.12

    def test_empty(self):
        result = _parse_block_trade_industry("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseBlockTradeMarketStat:
    def test_parses_rows(self):
        result = _parse_block_trade_market_stat(BLOCK_MARKET_STAT_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_block_trade_market_stat(BLOCK_MARKET_STAT_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["date"] == "2026-09-01"
        assert row["premium_pct"] == -1.50
        assert row["amount_wan"] == 50000.00
        assert row["count"] == 45

    def test_empty(self):
        result = _parse_block_trade_market_stat("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseDividendBonus:
    def test_parses_rows(self):
        result = _parse_dividend_bonus(DIVIDEND_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_dividend_bonus(DIVIDEND_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["bonus_share"] == 0
        assert row["transfer_share"] == 0
        assert row["total_share"] == 0
        assert row["dividend_yuan"] == 23.882
        assert row["eps"] == 12.50
        assert row["net_asset"] == 15.20
        assert row["reserve"] == 2.10
        assert row["retained"] == 8.50
        assert row["plan_date"] == "2026-03-29"
        assert row["record_date"] == "2026-06-15"
        assert row["ex_date"] == "2026-06-16"
        assert row["status"] == "已实施"

    def test_empty(self):
        result = _parse_dividend_bonus("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseEarningsForecast:
    def test_parses_rows(self):
        result = _parse_earnings_forecast(EARNINGS_FC_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_earnings_forecast(EARNINGS_FC_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["report_period"] == "2026-09-30"
        assert row["forecast_type"] == "业绩预增"
        assert "净利润同比增长" in row["content"]
        assert row["forecast_date"] == "2026-10-15"

    def test_empty(self):
        result = _parse_earnings_forecast("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseEarningsExpress:
    def test_parses_rows(self):
        result = _parse_earnings_express(EARNINGS_EX_MD, TICKER, DATE, {})
        assert result["total"] == 1
        assert len(result["items"]) == 1

    def test_first_row_fields(self):
        result = _parse_earnings_express(EARNINGS_EX_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["forecast_type"] == "业绩预增"

    def test_empty(self):
        result = _parse_earnings_express("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseAnalystRating:
    def test_parses_rows(self):
        result = _parse_analyst_rating(ANALYST_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_analyst_rating(ANALYST_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["report_count"] == 43.0
        assert row["overall_rating"] == "买入"
        assert row["buy"] == 34.0
        assert row["overweight"] == 9.0
        assert row["neutral"] == 0.0
        assert row["underweight"] == 0.0
        assert row["sell"] == 0.0
        assert row["eps_t"] == 65.85
        assert row["eps_t1"] == 67.25
        assert row["eps_t2"] == 71.13
        assert row["eps_t3"] == 75.18

    def test_empty(self):
        result = _parse_analyst_rating("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


class TestParseInstitutionalHold:
    def test_parses_rows(self):
        result = _parse_institutional_hold(INST_HOLD_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_institutional_hold(INST_HOLD_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["index"] == 1
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["holder"] == "香港中央结算有限公司"
        assert row["holder_type"] == "其它"
        assert row["shares"] == 486007100
        assert row["shares_change"] == 0
        assert row["change_pct"] == 0.0011
        assert row["change_dir"] == "不变"
        assert row["float_value"] == 1516342152
        row2 = result["items"][1]
        assert row2["shares_change"] == 2120000
        assert row2["change_dir"] == "增加"

    def test_empty(self):
        result = _parse_institutional_hold("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


FUND_FLOW_INDUSTRY_MD = """# 行业资金流 (主力净流入) | 2026-09-24
# Source: 东财 datacenter RPT_INDUSTRY_FUNDFLOW

板块 | 涨跌幅% | 主力净流入(亿) | 主力净占比% | 超大单(亿) | 大单(亿) | 中单(亿) | 小单(亿) | 领涨股
汽车零部件 | -0.64 | 9.90 | 2.23 | 5.43 | 4.47 | -0.69 | -9.74 | 均胜电子
军工电子Ⅱ | -0.74 | 7.50 | 3.85 | 7.07 | 0.42 | 0.60 | -8.11 | 雷科防务
"""

FUND_FLOW_CONCEPT_MD = """# 概念资金流 (主力净流入) | 2026-09-24
# Source: 东财 datacenter RPT_CONCEPT_FUNDFLOW

板块 | 涨跌幅% | 主力净流入(亿) | 主力净占比% | 超大单(亿) | 大单(亿) | 中单(亿) | 小单(亿) | 领涨股
大飞机 | -1.04 | 10.47 | 3.31 | 9.49 | 0.98 | -0.95 | -9.61 | 雷科防务
"""


class TestBoardFundFlowParse:
    """Phase 12.01 — 行业/概念板块资金流 parser（共用 _parse_board_fund_flow）。"""

    def test_industry_rows(self):
        result = _parse_board_fund_flow(FUND_FLOW_INDUSTRY_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2

    def test_first_row_fields(self):
        result = _parse_board_fund_flow(FUND_FLOW_INDUSTRY_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["board_name"] == "汽车零部件"
        assert row["change_pct"] == -0.64
        assert row["net_inflow_yi"] == 9.90
        assert row["net_inflow_pct"] == 2.23
        assert row["super_deal_yi"] == 5.43
        assert row["big_deal_yi"] == 4.47
        assert row["mid_deal_yi"] == -0.69
        assert row["small_deal_yi"] == -9.74
        assert row["lead_stock"] == "均胜电子"

    def test_concept_rows(self):
        result = _parse_board_fund_flow(FUND_FLOW_CONCEPT_MD, TICKER, DATE, {})
        assert result["total"] == 1
        assert result["items"][0]["board_name"] == "大飞机"
        assert result["items"][0]["lead_stock"] == "雷科防务"

    def test_registered_for_both_features(self):
        """两个 feature key 共用同一 parser，且都声明了当日 1h TTL。"""
        assert FEATURE_TABLE["industry_fund_flow"]["parse"] is _parse_board_fund_flow
        assert FEATURE_TABLE["concept_fund_flow"]["parse"] is _parse_board_fund_flow
        assert FEATURE_TABLE["industry_fund_flow"]["cache_ttl"] == 3600
        assert FEATURE_TABLE["concept_fund_flow"]["cache_ttl"] == 3600

    def test_empty(self):
        result = _parse_board_fund_flow("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


HOLDER_NUM_MD = """# 股东户数 | 600519
# Source: 东财 datacenter RPT_HOLDERNUMLATEST

报告期 | 股东户数 | 较上期增减 | 环比增幅% | 公告日期
2026-06-30 | 296,404 | 53,245 | 21.90 | 2026-08-15
2026-03-31 | 243,159 | -8,000 | -3.19 | 2026-04-22
"""

FREE_HOLDERS_MD = """# 十大流通股东 | 600519.SH | 2026-06-30
# Source: 东财 securities RPT_F10_EH_FREEHOLDERS

报告期 | 排名 | 股东名称 | 持股数量(万股) | 占流通股比%
2026-06-30 | 1 | 中国贵州茅台酒厂(集团)有限责任公司 | 68,128.29 | 54.50
2026-06-30 | 2 | 贵州省国有资本运营有限责任公司 | 5,699.68 | 4.56
"""

HOLDER_INCREASE_MD = """# 股东增减持 | 600519
# Source: 东财 datacenter RPT_SHARE_HOLDER_INCREASE

公告日 | 股东名称 | 方向 | 变动股数(万股) | 变动后持股比例%
2025-12-30 | 中国贵州茅台酒厂(集团)有限责任公司 | 增持 | 127.4234 | 54.40
2025-09-02 | 中国贵州茅台酒厂(集团)技术开发有限公司 | 增持 | 3.14 | 2.22
"""


class TestHolderStructureParse:
    """Phase 12.02 — 股东户数 / 十大流通股东 / 股东增减持 parser。"""

    def test_holder_num_rows(self):
        result = _parse_holder_num(HOLDER_NUM_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["end_date"] == "2026-06-30"
        assert row["holder_num"] == 296404
        assert row["holder_num_change"] == 53245
        assert row["holder_num_ratio"] == 21.90
        assert row["hold_notice_date"] == "2026-08-15"

    def test_free_holders_rows(self):
        result = _parse_free_holders(FREE_HOLDERS_MD, TICKER, DATE, {})
        assert result["total"] == 2
        top = result["items"][0]
        assert top["holder_rank"] == 1
        assert "茅台酒厂(集团)" in top["holder_name"]
        assert top["hold_num_wan"] == 68128.29
        assert top["free_ratio"] == 54.50

    def test_holder_increase_rows(self):
        result = _parse_holder_increase(HOLDER_INCREASE_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["direction"] == "增持"
        assert row["change_num_wan"] == 127.4234
        assert row["hold_ratio"] == 54.40

    def test_registered(self):
        assert FEATURE_TABLE["holder_num"]["parse"] is _parse_holder_num
        assert FEATURE_TABLE["free_holders"]["cache_ttl"] == 259200
        assert "cache_ttl" not in FEATURE_TABLE["holder_increase"]

    def test_empty(self):
        for parser in (_parse_holder_num, _parse_free_holders, _parse_holder_increase):
            result = parser("", TICKER, DATE, {})
            assert result["items"] == []
            assert result["total"] == 0


PLEDGE_MARKET_MD = """# 市场质押统计
# Source: 东财 datacenter RPT_CSDC_STATISTICS

日期 | 质押公司数 | 质押股数(亿股) | 质押市值(亿元) | 沪深300指数 | 沪深300涨跌幅%
2026-09-24 | 2,210 | 2,812.26 | 26,078.91 | 4,439.14 | -1.51
"""

PLEDGE_INDUSTRY_MD = """# 行业质押统计
# Source: 东财 datacenter RPT_CSDC_INDUSTRY_STATISTICS

行业 | 平均质押比例% | 质押市值(亿元) | 质押股数(亿股)
多元金融 | 18.14 | 371.27 | 75.20
医药商业 | 16.59 | 222.13 | 37.58
"""

PLEDGE_STOCK_MD = """# 个股质押
# Source: 东财 datacenter RPT_CSDC_LIST_NEWEST

日期 | 代码 | 简称 | 行业 | 质押比例% | 质押笔数 | 质押市值(亿元)
2026-09-24 | 600370 | *ST三房 | 化学纤维 | 78.74 | 34 | 46.56
2026-09-24 | 600519 | 贵州茅台 | 白酒Ⅱ | 0.06 | 10 | 9.36
"""

BUYBACK_MD = """# 股票回购
# Source: 东财 datacenter RPTA_WEB_GPHG

公告日 | 代码 | 简称 | 回购金额(万元) | 回购数量(万股) | 回购最低价 | 回购最高价 | 市价 | 涨跌幅%
2026-09-24 | 300750 | 宁德时代 | 19,999.34 | 68.04 | 293.69 | 294.53 | 293.50 | -2.49
"""


class TestCorporateActionsParse:
    """Phase 12.03 — 质押（市场/行业/个股）+ 回购 parser。"""

    def test_pledge_market(self):
        result = _parse_pledge_market(PLEDGE_MARKET_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["trade_date"] == "2026-09-24"
        assert row["pledge_co_num"] == 2210
        assert row["pledged_shares_yi"] == 2812.26
        assert row["pledge_mv_yi"] == 26078.91

    def test_pledge_industry(self):
        result = _parse_pledge_industry(PLEDGE_INDUSTRY_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert result["items"][0]["industry"] == "多元金融"
        assert result["items"][0]["avg_pledge_ratio"] == 18.14

    def test_pledge_stock(self):
        result = _parse_pledge_stock(PLEDGE_STOCK_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert result["items"][0]["pledge_ratio"] == 78.74
        assert result["items"][1]["name"] == "贵州茅台"

    def test_buyback(self):
        result = _parse_buyback(BUYBACK_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["code"] == "300750"
        assert row["amount_wan"] == 19999.34
        assert row["shares_wan"] == 68.04
        assert row["price_low"] == 293.69

    def test_registered(self):
        assert FEATURE_TABLE["pledge_market"]["cache_ttl"] == 86400
        assert FEATURE_TABLE["pledge_industry"]["cache_ttl"] == 86400
        assert FEATURE_TABLE["pledge_stock"]["cache_ttl"] == 86400
        assert "cache_ttl" not in FEATURE_TABLE["buyback"]

    def test_empty(self):
        for parser in (_parse_pledge_market, _parse_pledge_industry, _parse_pledge_stock, _parse_buyback):
            result = parser("", TICKER, DATE, {})
            assert result["items"] == []
            assert result["total"] == 0


CONVERT_BOND_MD = """# 可转债列表
# Source: 东财 datacenter RPT_BOND_CB_LIST

转债代码 | 转债简称 | 市场 | 正股代码 | 正股简称 | 评级 | 规模(亿元) | 转股价 | 最新价 | 申购日 | 上市日 | 到期日
118077 | 莱特转债 | 沪 | 688150 | 莱特光电 | AA | 5.25 | 44.82 | 100.00 | 2026-09-29 | - | 2032-09-29
123288 | 隆新转债 | 深 | 301149 | 隆华新材 | AA | 9.60 | 9.16 | 100.00 | 2026-09-29 | - | 2032-09-29
"""


class TestConvertBondParse:
    """Phase 12.06 — 可转债列表 parser（RPT_BOND_CB_LIST）。"""

    def test_rows(self):
        result = _parse_convert_bond_list(CONVERT_BOND_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["bond_code"] == "118077"
        assert row["bond_name"] == "莱特转债"
        assert row["market"] == "沪"
        assert row["stock_code"] == "688150"
        assert row["stock_name"] == "莱特光电"
        assert row["rating"] == "AA"
        assert row["issue_scale_yi"] == 5.25
        assert row["convert_price"] == 44.82
        assert row["bond_price"] == 100.00
        assert row["public_start_date"] == "2026-09-29"
        assert row["listing_date"] == "-"  # 未上市以 - 占位（_cell 不做数值归一）
        assert row["expire_date"] == "2032-09-29"

    def test_registered(self):
        assert FEATURE_TABLE["convert_bond_list"]["parse"] is _parse_convert_bond_list
        assert FEATURE_TABLE["convert_bond_list"]["cache_ttl"] == 3600

    def test_empty(self):
        result = _parse_convert_bond_list("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


STOCK_NOTICES_MD = """# 公司公告 | 600519
# Source: 东财 np-anotice（个股公告）

公告日 | 分类 | 标题
2026-08-15 | 其他 | 贵州茅台:贵州茅台关于召开2026年半年度业绩说明会的公告
2026-08-15 | 半年度报告摘要 | 贵州茅台:贵州茅台2026年半年度报告摘要
"""


class TestStockNoticesParse:
    """Phase 12.04 — 公司公告 parser（np-anotice 个股公告流）。"""

    def test_rows(self):
        result = _parse_stock_notices(STOCK_NOTICES_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["notice_date"] == "2026-08-15"
        assert row["column_name"] == "其他"
        assert "业绩说明会" in row["title"]

    def test_registered_default_ttl(self):
        entry = FEATURE_TABLE["stock_notices"]
        assert entry["parse"] is _parse_stock_notices
        assert "cache_ttl" not in entry  # 公告及时性强，走默认 4h/24h

    def test_empty(self):
        result = _parse_stock_notices("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


RESEARCH_REPORTS_MD = """# 研报流 | 600519 | 2026-03-31 ~ 2026-09-27
# Source: 东财 reportapi（研究报告）

研报日期 | 券商 | 评级 | 分析师 | 标题
2026-09-21 | 诚通证券 | 买入 | 陈文倩 | 贵州茅台公司跟踪报告：以动销定投放
"""

RESEARCH_REPORTS_MKT_MD = """# 研报流 | 全市场 | 2026-03-31 ~ 2026-09-27
# Source: 东财 reportapi（研究报告）

研报日期 | 券商 | 评级 | 分析师 | 正股代码 | 正股简称 | 标题
2026-09-27 | 华鑫证券 | 买入 | 张涵 | 605117 | 德业股份 | 公司动态研究报告
"""


class TestResearchReportsParse:
    """Phase 12.05 — 研报流 parser（个股 5 列 / 全市场 7 列双模式）。"""

    def test_per_stock_rows(self):
        result = _parse_research_reports(RESEARCH_REPORTS_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["publish_date"] == "2026-09-21"
        assert row["org_name"] == "诚通证券"
        assert row["rating"] == "买入"
        assert row["researcher"] == "陈文倩"
        assert "以动销定投放" in row["title"]
        assert "stock_code" not in row  # 个股模式无正股列

    def test_market_rows(self):
        result = _parse_research_reports(RESEARCH_REPORTS_MKT_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["stock_code"] == "605117"
        assert row["stock_name"] == "德业股份"
        assert row["org_name"] == "华鑫证券"

    def test_registered_default_ttl(self):
        entry = FEATURE_TABLE["research_reports"]
        assert entry["parse"] is _parse_research_reports
        assert "cache_ttl" not in entry  # 券商观点按日发布，默认 4h/24h

    def test_empty(self):
        result = _parse_research_reports("", TICKER, DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


MACRO_GDP_MD = """# 国内生产总值(GDP)

| 季度 | GDP(亿元) | 第一产业 | 第二产业 | 第三产业 |
|-----|---------|---------|--------|
| 2026年第1-2季度 | 695704 | 31522 | 250473 | 413709 |
| 2026年第1季度 | 334193 | 11941 | 116135 | 206117 |

## GDP同比增长

| 季度 | 同比增长% |
|-----|---------|
| 2026年第1-2季度 | 5.2 |

## 产业结构占比

| 季度 | 第一产业% | 第二产业% | 第三产业% |
|-----|---------|---------|---------|
| 2026年第1-2季度 | 4.53 | 36.00 | 59.47 |
"""

MACRO_CPI_MD = """# 消费者物价指数(CPI)

## 月度CPI

- {'商品': '中国CPI月率报告', '日期': '1996-02-01', '今值': 2.1}
- {'商品': '中国CPI月率报告', '日期': '1996-03-01', '今值': 2.3, '前值': 2.1}
"""

MACRO_PMI_MD = """# 采购经理人指数(PMI)

- {'季度': '2026年第2季度', '企业景气指数-指数': 109.5, '企业景气指数-同比': 9.5, '企业景气指数-环比': 0.2}
"""


class TestMacroParse:
    """Phase 13 批次 — 宏观数据三件套 parser（GDP 三表合并 / CPI / PMI dict 行）。"""

    def test_gdp_nested_panel_shape(self):
        """三表 → MacroAnalysisPanel 消费的转置形状 {gdp: {trend, growth, structure}}。"""
        result = _parse_macro_gdp(MACRO_GDP_MD, TICKER, DATE, {})
        gdp = result["gdp"]
        assert len(gdp["trend"]) == 2
        assert gdp["trend"][0]["quarter"] == "2026年第1-2季度"
        assert gdp["trend"][0]["gdp"] == 695704
        assert gdp["trend"][1]["gdp"] == 334193
        # 增长表只覆盖一期
        assert len(gdp["growth"]) == 1
        assert gdp["growth"][0]["gdp_growth"] == 5.2
        assert gdp["structure"][0]["primary_pct"] == 4.53
        assert gdp["structure"][0]["tertiary_pct"] == 59.47

    def test_cpi_dict_lines(self):
        result = _parse_macro_cpi(MACRO_CPI_MD, TICKER, DATE, {})
        assert result["total"] == 2
        assert result["items"][0]["date"] == "1996-02-01"
        assert result["items"][0]["value"] == 2.1
        assert result["items"][0]["prev"] is None  # 首行无前值
        assert result["items"][1]["prev"] == 2.1

    def test_pmi_dict_lines(self):
        result = _parse_macro_pmi(MACRO_PMI_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["quarter"] == "2026年第2季度"
        assert row["index"] == 109.5
        assert row["yoy"] == 9.5
        assert row["mom"] == 0.2

    def test_registered(self):
        for feat, parser in (
            ("macro_gdp", _parse_macro_gdp),
            ("macro_cpi", _parse_macro_cpi),
            ("macro_pmi", _parse_macro_pmi),
        ):
            assert FEATURE_TABLE[feat]["parse"] is parser

    def test_empty(self):
        assert _parse_macro_gdp("", TICKER, DATE, {}) == {}  # 空数据 → {}（前端回落 rawMd）
        for parser in (_parse_macro_cpi, _parse_macro_pmi):
            result = parser("", TICKER, DATE, {})
            assert result["items"] == []
            assert result["total"] == 0


IPO_DECLARATION_MD = """# 新股发行预告

序号 | 证券代码 | 证券简称 | 申购日期 | 申购代码 | 申购价(元) | 发行量(万) | 网上发行量(万) | 申购上限(万) | 市盈率(摊薄) | 中签号公布日
1 | 920157 | 宇特光电 | 2026-09-21 | 920157 | 13.75 | 1766.67 | 1236.67 | 61.83 | 14.99 | -
2 | 301660 | 粤芯半导体 | 2026-09-24 | 301660 | 12.01 | 51264.60 | 17942.40 | 12.80 | -- | 09-29
"""

IPO_LISTING_MD = """# 新股上市预告

序号 | 证券代码 | 证券简称 | 上市日期 | 发行价(元) | 发行量(万) | 网上发行量(万) | 市盈率(摊薄) | 申购日期 | 中签率%
1 | 301686 | 中塑股份 | 2026-09-22 | 55.28 | 1233.29 | 457.80 | 22.20 | 2026-09-10 | 1.3361
"""


class TestIpoParse:
    """Phase 13 批次 — 新股申报/上市 parser（IpoCenterPanel 契约）。"""

    def test_declaration_rows(self):
        result = _parse_ipo_declaration(IPO_DECLARATION_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "920157"
        assert row["name"] == "宇特光电"
        assert row["subscribe_date"] == "2026-09-21"
        assert row["price"] == 13.75
        assert row["volume_wan"] == 1766.67
        assert row["subscribe_limit_wan"] == 61.83
        assert row["pe_ratio"] == 14.99
        assert row["lottery_date"] == "-"

    def test_declaration_handles_missing_pe(self):
        # "--" 市盈率 → None
        row = _parse_ipo_declaration(IPO_DECLARATION_MD, TICKER, DATE, {})["items"][1]
        assert row["pe_ratio"] is None
        assert row["lottery_date"] == "09-29"

    def test_listing_win_rate_as_fraction(self):
        result = _parse_ipo_listing(IPO_LISTING_MD, TICKER, DATE, {})
        row = result["items"][0]
        assert row["code"] == "301686"
        assert row["listing_date"] == "2026-09-22"
        assert row["pe_ratio"] == 22.20
        # 后端百分数 1.3361 → 小数 0.013361（面板 ×100 显示）
        assert abs(row["win_rate"] - 0.013361) < 1e-9

    def test_registered(self):
        assert FEATURE_TABLE["ipo_declaration"]["parse"] is _parse_ipo_declaration
        assert FEATURE_TABLE["ipo_listing"]["parse"] is _parse_ipo_listing

    def test_empty(self):
        for parser in (_parse_ipo_declaration, _parse_ipo_listing):
            result = parser("", TICKER, DATE, {})
            assert result["items"] == []
            assert result["total"] == 0


class TestFundParse:
    def test_purchase_preserves_panel_contract_and_source_rows(self):
        md = """# 基金发行列表
共 2 只基金
| 基金代码 | 基金简称 | 基金类型 | 最新净值 | 净值日期 | 申购状态 | 赎回状态 | 下一开放日 | 最低购买 | 日累计限额 | 手续费 |
|---|---|---|---|---|---|---|---|---|---|---|
| 000001 | 华夏成长 | 混合型 | 1.238 | 2026-09-25 | 开放申购 | 暂停赎回 | - | 10 | 10000 | 0.15% |
| 000002 | 华夏精选 | 股票型 | -- | - | 暂停申购 | 开放赎回 | 2026-10-01 | 100 | - | - |
"""
        result = _parse_fund_purchase(md, TICKER, DATE, {})
        assert result["total"] == 2
        assert len(result["items"]) == 2
        assert result["items"][0]["code"] == "000001"
        assert result["items"][0]["next_open"] == "-"
        assert result["items"][0]["fee_rate"] == 0.15
        assert result["issuing"][0]["code"] == "000001"
        assert result["upcoming"][0]["code"] == "000002"

    def test_section_tables_retain_original_columns(self):
        md = """# 基金公告
## reports
| 基金代码 | 公告标题 | 公告日期 |
|---|---|---|
| 000001 | 2026年第一季度报告 | 2026-04-20 |
## dividends
| 基金代码 | 分红方案 |
|---|---|
| 000002 | 每10份派0.5元 |
"""
        result = _parse_fund_announcement(md, TICKER, DATE, {})
        assert result["reports"][0]["公告标题"] == "2026年第一季度报告"
        assert result["dividends"][0]["基金代码"] == "000002"
        assert result["total"] == 2

    def test_scale_and_open_info_rows(self):
        md = """# 基金数据
共 1 只
| 基金类型 | 基金数量 | 基金规模(亿元) |
|---|---|---|
| 股票型 | 123 | 456.78 |
"""
        scale = _parse_fund_scale(md, TICKER, DATE, {})
        opened = _parse_fund_open_info(md, TICKER, DATE, {})
        assert scale["by_type"][0]["基金规模(亿元)"] == "456.78"
        assert opened["total"] == 1
        assert opened["items"] == scale["items"]

    def test_empty_and_registration(self):
        for feature, parser in (
            ("fund_purchase", _parse_fund_purchase),
            ("fund_announcement", _parse_fund_announcement),
            ("fund_scale", _parse_fund_scale),
            ("fund_open_info", _parse_fund_open_info),
        ):
            assert FEATURE_TABLE[feature]["parse"] is parser
            assert parser("暂无基金数据", TICKER, DATE, {})["total"] == 0


class TestCalendarAndActivityParse:
    def test_calendar_groups_all_five_event_types(self):
        md = """# 投资日历 | 2026-09-27

首发新股上市（共 1 条记录）
证券代码 | 证券简称 | 说明
  301688 | 电科思仪 | 首发新股上市日，发行价格12.00元/股

沪深停复牌（共 1 条记录）
证券代码 | 证券简称 | 停牌时间 | 复牌时间 | 说明 | 原因
  600001 | 邯郸钢铁 | 2026-09-27 | 2026-09-30 | 停牌 | 重大资产重组

特别处理（共 1 条记录）
证券代码 | 证券简称 | 说明
  000001 | ST平安 | 实施退市风险警示

限售解禁（共 1 条记录）
证券代码 | 证券简称 | 解禁日期 | 解禁数量(万) | 占总股本% | 解禁原因
  600519 | 贵州茅台 | 2026-09-27 | 12345.67 | 1.23 | 首发原股东限售股份
"""
        result = _parse_investment_calendar(md, TICKER, DATE, {})
        assert result["date"] == "2026-09-27"
        assert result["ipo_listing"][0]["code"] == "301688"
        assert "首发新股上市日" in result["ipo_listing"][0]["description"]
        assert result["suspension_resumption"][0]["suspend_date"] == "2026-09-27"
        assert result["suspension_resumption"][0]["reason"] == "重大资产重组"
        assert result["special_treatment"][0]["name"] == "ST平安"
        assert result["lockup_expiry"][0]["quantity_wan"] == pytest.approx(12345.67)
        assert result["lockup_expiry"][0]["ratio_pct"] == 1.23

    def test_activity_rows_and_registration(self):
        seat_md = """# 席位活跃度分析

周期: 3个月

共 2 个营业部
序号 | 营业部名称 | 龙虎榜成交额(万) | 上榜次数 | 买入额(万) | 卖出额(万) | 净买入额(万)
  1 | 国新证券北京分公司 | 4015.0 | 2 | 4015.0 | 0.0 | 4015.0
"""
        stock_md = """# 股票活跃度分析

周期: 1个月
日期范围: 2026-08-28 ~ 2026-09-27

共 1 只股票
序号 | 证券代码 | 证券简称 | 最近上榜日 | 龙虎榜成交额(万) | 上榜次数
  1 | 002172 | 澳洋健康 | 2026-08-26 | 12906.0 | 3
"""
        seats = _parse_seat_activity(seat_md, TICKER, DATE, {})
        stocks = _parse_stock_activity(stock_md, TICKER, DATE, {})
        assert seats["period"] == "3个月"
        assert seats["items"][0]["turnover_wan"] == 4015.0
        assert seats["items"][0]["net_buy_wan"] == 4015.0
        assert stocks["items"][0]["last_appear_date"] == "2026-08-26"
        assert stocks["items"][0]["appear_count"] == 3
        assert FEATURE_TABLE["investment_calendar"]["parse"] is _parse_investment_calendar
        assert FEATURE_TABLE["seat_activity"]["parse"] is _parse_seat_activity
        assert FEATURE_TABLE["stock_activity"]["parse"] is _parse_stock_activity

    def test_empty_calendar_has_all_groups(self):
        result = _parse_investment_calendar("# 投资日历 | 2026-09-27\n\n2026-09-27 无特别市场事件。", TICKER, DATE, {})
        for key in ("ipo_listing", "ipo_declaration", "suspension_resumption", "special_treatment", "lockup_expiry"):
            assert result[key] == []


class TestIndustryParse:
    def test_chain_categories_tree(self):
        md = """# 产业链分类

## 化工
- 涤纶纤维
- 氟化工
## 有色
- 稀土
"""
        result = _parse_industry_chain_categories(md, TICKER, DATE, {})
        assert result["categories"]["化工"] == ["涤纶纤维", "氟化工"]
        assert result["count"] == 2
        assert result["total"] == 3

    def test_chain_cards_sections(self):
        md = """# 产业链卡片

## hot

- 光模块 (+1.23%)
- 无人驾驶 (-0.45%)
## all

- 半导体 (+0.00%)
"""
        result = _parse_industry_chain_chains(md, TICKER, DATE, {})
        assert result["hot"][0] == {"name": "光模块", "change_pct": 1.23, "has_data": True}
        assert result["hot"][1]["change_pct"] == -0.45
        assert result["all"][0]["name"] == "半导体"
        assert result["total"] == 3

    def test_overview_composes_both(self):
        md = """# 产业链平台

## 分类 (1 个大类)

### 化工
- 涤纶纤维

## hot

- 光模块 (+2.00%)
"""
        result = _parse_industry_chain_overview(md, TICKER, DATE, {})
        assert result["categories"]["categories"]["化工"] == ["涤纶纤维"]
        assert result["chains"]["hot"][0]["change_pct"] == 2.0

    def test_industry_list_rows_and_cap_unit(self):
        md = """# 行业板块列表
共 2 个行业
| 板块名称 | 涨跌幅 | 总市值 | 换手率 | 涨/跌 |
|---------|-------|-------|-------|-------|
| 半导体 | +2.35% | 12300亿 | 1.80% | 45/12 |
| 白酒 | -0.50% | 8000亿 | 0.90% | 3/20 |
"""
        result = _parse_industry_list(md, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["industries"][0]
        assert row["name"] == "半导体"
        assert row["change_pct"] == 2.35
        assert row["total_market_cap"] == pytest.approx(12300e8)
        assert row["turnover_rate"] == 1.80
        assert row["up_count"] == 45 and row["down_count"] == 12

    def test_commodity_history(self):
        md = """# 商品价格
## WTI原油 (美元/桶)
价格: 83.53  涨跌: +1.30 (+1.58%)

| 日期 | 价格 | 涨跌 | 涨跌幅 |
|-----|-----|-----|-------|
| 2026-08-27 | 83.53 | +1.30 | +1.58% |
| 2026-08-26 | 82.23 | -0.13 | -0.16% |
"""
        result = _parse_industry_commodity(md, TICKER, DATE, {})
        c = result["commodities"][0]
        assert c["name"] == "WTI原油"
        assert c["unit"] == "美元/桶"
        assert c["price"] == 83.53
        assert c["change_pct"] == 1.58
        assert c["history"][1]["change"] == -0.13

    def test_data_overview_and_detail(self):
        overview_md = """# 行业数据

## 行业分类 (2)

- 能源
- 钢铁

## 商品价格
### WTI原油 (美元/桶)
价格: 83.53  涨跌: +1.30 (+1.58%)
"""
        overview = _parse_industry_data_overview(overview_md, TICKER, DATE, {})
        assert overview["list"]["categories"] == ["能源", "钢铁"]
        assert overview["commodity"]["commodities"][0]["name"] == "WTI原油"

        detail_md = """# 半导体 行业详情

## 成分股 (1)

- 688981 中芯国际

## 近期走势

- 2026-09-25 +2.35%
"""
        detail = _parse_industry_detail(detail_md, TICKER, DATE, {})
        assert detail["name"] == "半导体"
        assert detail["stocks"] == ["688981 中芯国际"]
        assert detail["history"] == ["2026-09-25 +2.35%"]

    def test_registration(self):
        for feature, parser in (
            ("industry_chain_categories", _parse_industry_chain_categories),
            ("industry_chain_chains", _parse_industry_chain_chains),
            ("industry_chain_overview", _parse_industry_chain_overview),
            ("industry_list", _parse_industry_list),
            ("industry_detail", _parse_industry_detail),
            ("industry_commodity", _parse_industry_commodity),
            ("industry_data_overview", _parse_industry_data_overview),
        ):
            assert FEATURE_TABLE[feature]["parse"] is parser


class TestSurveyStatsFuturesParse:
    def test_survey_rows(self):
        md = """# 调研互动 (机构调研统计) | 2026-09-26

序号 | 证券代码 | 证券简称 | 所属行业 | 最新调研日 | 近一月调研 | 近三月调研 | 近半年调研 | 近一月机构 | 近三月机构 | 近半年机构 | 最新价 | 涨跌幅%
  1 | 600159 | 大龙地产 | 房地产开发 | 2026-09-29 | 1 | 1 | 1 | 1 | 1 | 1 | 2.72 | -0.37
"""
        result = _parse_survey_interaction(md, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "600159"
        assert row["last_survey_date"] == "2026-09-29"
        assert row["price"] == 2.72
        assert row["change_pct"] == -0.37

    def test_market_statistics_three_sections(self):
        md = """# 市场统计 | 2026-09-26

## 市场规模统计

交易所 | 上市股票数(只) | 上市公司数(个) | 市价总值(亿) | 流通市值(亿) | 流通股本(亿股) | 平均市盈率 | 科创板平均市盈率
  上交所 | 2,361 | 2,323 | 679,242.85 | 600,041.34 | 48,657.33 | 16.86 | 117.56

## 成交概况（品种分类）

市场 | 品种 | 数量 | 成交金额(亿)
  深交所 | 基金 | 1,059 | 1,035.57

## 投资者情况（中国结算月度）

月份 | 新增投资者(万) | 期末投资者总量(万) | A股账户(万) | 沪深总市值(亿) | 户均市值(万)
  2023-08 | 99.59 | 22,141.58 | 22,082.23 | 808,664.77 | 36.62
"""
        result = _parse_market_statistics(md, TICKER, DATE, {})
        assert result["scale"]["total"] == 1
        assert result["scale"]["items"][0]["market_cap_yi"] == 679242.85
        assert result["scale"]["items"][0]["pe_avg"] == 16.86
        assert result["turnover"]["items"][0] == {
            "market": "深交所", "variety": "基金", "count": 1059.0, "amount_yi": 1035.57,
        }
        assert result["investors"]["items"][0]["month"] == "2023-08"

    def test_futures_contracts_and_totals(self):
        md = """# 股指期货持仓龙虎榜 | 品种: IF | 2026-09-24

## 合约 IF2612

### 成交量龙虎榜

名次 | 会员简称 | 成交量 | 增减
  1 | 中信期货 | 22,092 | +6848
  本日合计 | — | 86,000 | +31855

### 多头持仓龙虎榜

名次 | 会员简称 | 多单持仓 | 增减
  1 | 中信期货 | 12,000 | +300

### 空头持仓龙虎榜

名次 | 会员简称 | 空单持仓 | 增减
  1 | 海通期货 | 9,000 | -120
"""
        result = _parse_futures_position(md, TICKER, DATE, {})
        assert result["variety"] == "IF"
        assert result["date"] == "2026-09-24"
        assert result["total"] == 1
        c = result["contracts"][0]
        assert c["symbol"] == "IF2612"
        assert c["volume"]["items"][0] == {"rank": 1.0, "member": "中信期货", "value": 22092.0, "change": 6848.0}
        assert c["volume"]["total"] == {"rank": None, "member": "本日合计", "value": 86000.0, "change": 31855.0}
        assert c["long"]["items"][0]["value"] == 12000.0
        assert c["short"]["items"][0]["change"] == -120.0

    def test_registration_and_empty(self):
        assert FEATURE_TABLE["survey_interaction"]["parse"] is _parse_survey_interaction
        assert FEATURE_TABLE["market_statistics"]["parse"] is _parse_market_statistics
        assert FEATURE_TABLE["futures_position"]["parse"] is _parse_futures_position
        for parser in (_parse_survey_interaction, _parse_futures_position):
            assert parser("", TICKER, DATE, {})["total"] == 0
        empty = _parse_market_statistics("", TICKER, DATE, {})
        assert empty["scale"]["items"] == [] and empty["turnover"]["items"] == []


class TestReferenceParse:
    """工单 09 — 深交所更名真源 + ST 派生 parser。"""

    def test_company_name_changes_rows_and_total(self):
        md = """# 备查资料 (公司更名) | 2026-06-30 ~ 2026-09-28

数据源: 深交所-名称变更（简称变更，仅覆盖深市证券）
共 53 条更名记录（第 1 页，每页 50 条）

序号 | 变更日期 | 证券代码 | 证券简称 | 变更前 | 变更后
  1 | 2026-09-28 | 300096 | 易联众 | ST易联众 | 易联众
  2 | 2026-09-11 | 301689 | 电科思仪 | N电科思仪 | C电科思仪
"""
        result = _parse_company_name_changes(md, TICKER, DATE, {})
        assert result["total"] == 53
        assert result["source_symbol"] == "简称变更"
        assert result["items"][0] == {
            "change_date": "2026-09-28", "code": "300096", "name": "易联众",
            "before": "ST易联众", "after": "易联众",
        }

    def test_st_changes_direction(self):
        md = """# 备查资料 (ST变更) | 2026-06-30 ~ 2026-09-28

数据源: 深交所-简称变更派生（实施/撤销ST，仅覆盖深市证券）
共 2 条ST变更记录（第 1 页，每页 50 条）

序号 | 变更日期 | 证券代码 | 证券简称 | 变更前简称 | 变更后简称 | 方向
  1 | 2026-09-28 | 300096 | 易联众 | ST易联众 | 易联众 | 撤销ST
  2 | 2026-07-01 | 000010 | 美生 | 美生 | ST美生 | 实施ST
"""
        result = _parse_st_changes(md, TICKER, DATE, {})
        assert result["total"] == 2
        assert result["items"][0]["direction"] == "撤销ST"
        assert result["items"][1]["direction"] == "实施ST"

    def test_registration_and_empty(self):
        assert FEATURE_TABLE["company_name_changes"]["parse"] is _parse_company_name_changes
        assert FEATURE_TABLE["st_changes"]["parse"] is _parse_st_changes
        assert _parse_company_name_changes("", TICKER, DATE, {})["items"] == []
        assert _parse_st_changes("", TICKER, DATE, {})["items"] == []


class TestConsensusParse:
    """工单 17 余项 — 机构一致预期（RPT_WEB_RESPREDICT）。"""

    def test_rows_and_marks(self):
        md = """# 机构一致预期 | 600519
# Source: 东财 datacenter RPT_WEB_RESPREDICT

证券代码 | 证券简称 | 评级机构数 | 买入 | 增持 | 中性 | 减持 | 卖出 | 目标价低(元) | 目标价高(元) | 年度1 | EPS1(元) | 年度2 | EPS2(元)
600519 | 贵州茅台 | 43 | 34 | 9 | 0 | 0 | 0 | - | - | 2025A | 65.85 | 2026E | 67.25
"""
        result = _parse_consensus_estimate(md, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["rating_org_num"] == 43
        assert row["rating_buy"] == 34
        assert row["rating_add"] == 9
        assert row["aim_price_min"] is None  # 空目标价 → None
        assert row["year1"] == "2025A"
        assert row["eps1"] == 65.85
        assert row["year2"] == "2026E"
        assert row["eps2"] == 67.25

    def test_registration_and_empty(self):
        assert FEATURE_TABLE["consensus_estimate"]["parse"] is _parse_consensus_estimate
        assert _parse_consensus_estimate("", TICKER, DATE, {})["items"] == []


class TestHkIpoParse:
    """工单 08 — 港股新股（aastocks 真源）。"""

    def test_both_sections_and_hk_codes(self):
        md = """# 港股新股（IPO） | 2026-09-29
# Source: 阿斯达克 aastocks 新股频道

## 招股中

代码 | 名称 | 行业 | 招股价 | 每手股数 | 入场费(港元) | 招股截止日 | 上市日期
01256 | 奕斯伟计算 | 电子元件 | 1.48-1.59 | 2000 | 3212.07 | 2026-10-06 | 2026-10-09

## 已上市（半新股）

上市日期 | 代码 | 名称 | 上市价 | 超额倍数
2026-09-22 | 09856 | 纳真科技 | 32.96 | 34.2
2026-09-21 | 06727 | 星环科技 | 49.00 | 72.9
"""
        result = _parse_hk_ipo(md, TICKER, DATE, {})
        assert result["total"] == 3
        sub = result["subscribing"][0]
        assert sub["code"] == "01256"
        assert sub["price_range"] == "1.48-1.59"
        assert sub["lot_size"] == 2000.0
        assert sub["entry_fee"] == 3212.07
        assert sub["deadline"] == "2026-10-06"
        listed = result["listed"][0]
        assert listed["code"] == "09856"
        assert listed["offer_price"] == 32.96
        # 票内验收：代码必须为 5 位港股码（0 开头），非 A 股 6 位码
        for it in result["items"]:
            assert len(it["code"]) == 5 and it["code"].startswith("0")

    def test_registration_and_empty(self):
        assert FEATURE_TABLE["hk_ipo"]["parse"] is _parse_hk_ipo
        assert _parse_hk_ipo("", TICKER, DATE, {})["total"] == 0


MARGIN_DETAIL_MD = """市场: 沪市
日期: 2026-09-27

共 2000 只标的，展示前 50
序号 | 证券代码 | 证券简称 | 融资余额(亿) | 融资买入(亿) | 融资偿还(亿) | 净买入(亿) | 融券余量 | 融券卖出 | 融券偿还 | 净卖出
1 | 601318 | 中国平安 | 358.36亿 | 2.36亿 | 2.64亿 | -0.28亿 | 594.48万 | 2.14万 | 0.65万 | 1.49万
2 | 600519 | 贵州茅台 | 172.26亿 | 2.88亿 | 2.54亿 | 0.33亿 | 20.90万 | 5.16万 | 0.30万 | 4.86万
"""

MARGIN_STAT_MD = """# 融资融券市场统计

市场: 全市场

近 30 个交易日
日期 | 融资余额(亿) | 融资买入(亿) | 融券余量 | 融券余量金额(亿) | 融资融券余额(亿)
2026-08-14 | 13549.98亿 | 1015.95亿 | 2,883,001,415 | 165.63亿 | 13715.61亿
"""

MARGIN_INDUSTRY_MD = """# 融资融券行业分布 | 2026-09-28
# Source: 东财 datacenter RPTA_WEB_BKJYMXN
# Retrieved: 2026-09-29 10:00:00
# 共 127 个行业板块（按融资余额降序，展示前 3）

板块 | 融资余额(亿) | 融资余额占比% | 融券余额(亿) | 两融余额(亿) | 占流通市值比%
半导体 | 2531.76 | 10.31 | 15.21 | 2546.97 | 3.26
通信设备 | 1297.16 | 5.28 | 7.49 | 1304.65 | 3.70
证券Ⅱ | 1255.69 | 5.11 | 4.63 | 1260.32 | 4.58
"""


class TestMarginParse:
    """Phase 13 批次 — 融资融券 parser（MarginTradingPanel 契约，元/股量纲）。"""

    def test_detail_rows_and_units(self):
        result = _parse_margin_detail(MARGIN_DETAIL_MD, TICKER, DATE, {})
        assert result["total"] == 2000
        assert result["market"] == "沪市"
        row = result["items"][0]
        assert row["code"] == "601318"
        assert row["margin_balance"] == 358.36e8  # 亿 → 元
        assert row["net_buy"] == pytest.approx(-0.28e8)
        assert row["short_qty"] == 594.48e4  # 万 → 股

    def test_stat_rows_and_units(self):
        result = _parse_margin_market_stat(MARGIN_STAT_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["date"] == "2026-08-14"
        assert row["margin_balance"] == 13549.98e8
        assert row["short_qty"] == 2883001415  # 逗号数字原值
        assert row["total_balance"] == 13715.61e8

    def test_registered(self):
        assert FEATURE_TABLE["margin_detail"]["parse"] is _parse_margin_detail
        assert FEATURE_TABLE["margin_market_stat"]["parse"] is _parse_margin_market_stat

    def test_quantity_parser(self):
        assert _parse_cn_quantity("358.36亿") == 358.36e8
        assert _parse_cn_quantity("594.48万") == 594.48e4
        assert _parse_cn_quantity("2,883,001,415") == 2883001415.0
        assert _parse_cn_quantity("-0.28亿") == pytest.approx(-0.28e8)
        assert _parse_cn_quantity("-") is None

    def test_empty(self):
        for parser in (_parse_margin_detail, _parse_margin_market_stat):
            result = parser("", TICKER, DATE, {})
            assert result["items"] == []

    def test_industry_rows_and_units(self):
        result = _parse_margin_industry(MARGIN_INDUSTRY_MD, TICKER, DATE, {})
        assert result["board_type"] == "行业"
        assert result["date"] == "2026-09-28"
        assert result["total"] == 127
        assert len(result["items"]) == 3
        row = result["items"][0]
        assert row["industry"] == "半导体"
        assert row["margin_balance"] == pytest.approx(2531.76e8)  # 亿 → 元
        assert row["margin_ratio_pct"] == pytest.approx(10.31)
        assert row["short_balance"] == pytest.approx(15.21e8)
        assert row["total_balance"] == pytest.approx(2546.97e8)
        assert row["market_cap_ratio_pct"] == pytest.approx(3.26)

    def test_industry_registered_structured(self):
        assert FEATURE_TABLE["margin_industry"]["parse"] is _parse_margin_industry

    def test_industry_empty(self):
        result = _parse_margin_industry("", TICKER, DATE, {})
        assert result["items"] == []


# ── Phase 15.01: 商誉 + 股东大会（东财 datacenter 特色数据） ──────────────────

GOODWILL_MARKET_MD = """# A股商誉市场概况
# Source: 东财 datacenter RPT_GOODWILL_MARKETSTATISTICS
# Retrieved: 2026-09-29 17:10:00

报告期 | 商誉(亿) | 商誉减值(亿) | 净资产(亿) | 商誉占净资产比例% | 商誉减值占净资产比例% | 净利润规模(亿) | 商誉减值占净利润比例%
2026-06-30 | 12313.50 | - | 570519.21 | 2.16 | - | 24333.60 | -
2024-12-31 | 11950.95 | -517.40 | 519219.97 | 2.30 | -0.10 | 36992.78 | -1.40
"""

GOODWILL_INDUSTRY_MD = """# 行业商誉 | 2026-06-30
# Source: 东财 datacenter RPT_GOODWILL_INDUSTATISTICS
# Retrieved: 2026-09-29 17:10:00

行业 | 公司家数 | 商誉(亿) | 净资产(亿) | 商誉占净资产比例% | 净利润(亿)
酒店餐饮 | 5 | 161.69 | 302.16 | 53.51 | 9.90
房地产服务 | 10 | 81.22 | 286.16 | 28.38 | 6.20
"""

GOODWILL_STOCK_MD = """# 个股商誉明细 | 2026-06-30
# Source: 东财 datacenter RPT_GOODWILL_STOCKDETAILS
# Retrieved: 2026-09-29 17:10:00

代码 | 简称 | 市场 | 商誉(亿) | 上年商誉(亿) | 商誉占净资产比例% | 净利润(亿) | 净利润同比% | 公告日期
601318 | 中国平安 | 沪市主板 | 379.69 | 458.86 | 2.61 | 925.85 | 36.06 | 2026-08-21
300713 | 英可瑞 | 创业板 | 0.00 | 0.29 | 0.00 | -0.41 | -59.33 | 2026-09-18
"""

GOODWILL_PREDICT_MD = """# 商誉减值预期明细 | 2026-06-30
# Source: 东财 datacenter RPT_GOODWILL_STOCKPREDICT
# Retrieved: 2026-09-29 17:10:00

代码 | 简称 | 行业 | 预告类型 | 预计净利润下限(亿) | 预计净利润上限(亿) | 业绩变动下限% | 业绩变动上限% | 最新商誉(亿) | 公告日期
600828 | 茂业商业 | 一般零售 | 首亏 | -1.96 | -1.44 | -666.18 | -516.00 | 10.08 | 2026-07-15
"""

SHAREHOLDER_MEETING_MD = """# 股东大会
# Source: 东财 datacenter RPT_GENERALMEETING_DETAIL
# Retrieved: 2026-09-29 17:10:00

代码 | 简称 | 会议名称 | 类型 | 股权登记日 | 现场会日 | 网络投票起 | 网络投票止 | 公告日期 | 状态
600519 | 贵州茅台 | 2025年年度股东大会 | 年度股东大会 | 2026-06-02 | - | 2026-06-11 | 2026-06-11 | 2026-05-22 | 正常召开
000055 | 方大集团 | 2026年第1次临时股东大会 | 临时股东大会 | 2026-09-29 | - | 2026-10-15 | 2026-10-15 | 2026-09-22 | 正常召开
"""


class TestGoodwillParse:
    """Phase 15.01 — 商誉四表 + 股东大会 parser（东财 datacenter）。"""

    def test_market_rows_and_units(self):
        result = _parse_goodwill_market(GOODWILL_MARKET_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["report_date"] == "2026-06-30"
        assert row["goodwill_yi"] == pytest.approx(12313.50)
        assert row["net_assets_yi"] == pytest.approx(570519.21)
        assert row["goodwill_ratio_pct"] == pytest.approx(2.16)
        assert row["goodwill_change_yi"] is None  # "-" → None

    def test_industry_rows_and_units(self):
        result = _parse_goodwill_industry(GOODWILL_INDUSTRY_MD, TICKER, DATE, {})
        assert result["report_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["industry"] == "酒店餐饮"
        assert row["company_count"] == pytest.approx(5)
        assert row["goodwill_yi"] == pytest.approx(161.69)
        assert row["goodwill_ratio_pct"] == pytest.approx(53.51)

    def test_stock_rows_and_units(self):
        result = _parse_goodwill_stock(GOODWILL_STOCK_MD, TICKER, DATE, {})
        assert result["report_date"] == "2026-06-30"
        row = result["items"][0]
        assert row["code"] == "601318"
        assert row["name"] == "中国平安"
        assert row["market"] == "沪市主板"
        assert row["goodwill_yi"] == pytest.approx(379.69)
        assert row["goodwill_prev_yi"] == pytest.approx(458.86)
        assert row["net_profit_yoy_pct"] == pytest.approx(36.06)
        assert row["notice_date"] == "2026-08-21"

    def test_predict_rows_and_units(self):
        result = _parse_goodwill_predict(GOODWILL_PREDICT_MD, TICKER, DATE, {})
        assert result["report_date"] == "2026-06-30"
        row = result["items"][0]
        assert row["code"] == "600828"
        assert row["predict_type"] == "首亏"
        assert row["netprofit_lower_yi"] == pytest.approx(-1.96)
        assert row["change_lower_pct"] == pytest.approx(-666.18)
        assert row["newest_goodwill_yi"] == pytest.approx(10.08)

    def test_shareholder_meeting_rows(self):
        result = _parse_shareholder_meeting(SHAREHOLDER_MEETING_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["meeting_title"] == "2025年年度股东大会"
        assert row["meeting_type"] == "年度股东大会"
        assert row["equity_record_date"] == "2026-06-02"
        assert row["web_start_date"] == "2026-06-11"
        assert row["state"] == "正常召开"

    def test_registered_structured(self):
        assert FEATURE_TABLE["goodwill_market"]["parse"] is _parse_goodwill_market
        assert FEATURE_TABLE["goodwill_industry"]["parse"] is _parse_goodwill_industry
        assert FEATURE_TABLE["goodwill_stock"]["parse"] is _parse_goodwill_stock
        assert FEATURE_TABLE["goodwill_predict"]["parse"] is _parse_goodwill_predict
        assert FEATURE_TABLE["shareholder_meeting"]["parse"] is _parse_shareholder_meeting

    def test_empty(self):
        for parser in (
            _parse_goodwill_market,
            _parse_goodwill_industry,
            _parse_goodwill_stock,
            _parse_goodwill_predict,
            _parse_shareholder_meeting,
        ):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 15.02: 再融资（增发/配股）+ 估值分析 + 高管持股 ──────────────────────

SEO_DETAIL_MD = """# 增发明细
# Source: 东财 datacenter RPT_SEO_DETAIL
# Retrieved: 2026-09-29 19:30:00

代码 | 简称 | 类型 | 发行数量(万股) | 发行价(元) | 募资总额(亿) | 募资净额(亿) | 发行方式 | 发行日期 | 上市日期
603014 | 威高血净 | 定向增发 | 27704.47 | 30.72 | 85.11 | 85.11 | 网下定价发行 | 2026-09-15 | 2026-09-22
001228 | 永泰运 | 定向增发 | 1070.66 | 23.35 | 2.50 | 2.45 | 网下定价发行 | 2026-09-15 | 2026-10-12
"""

RIGHTS_ISSUE_MD = """# 配股明细
# Source: 东财 datacenter RPT_IPO_ALLOTMENT
# Retrieved: 2026-09-29 19:30:00

代码 | 简称 | 配股代码 | 配股比例(每10股) | 配股价(元) | 配股数量(万股) | 募资总额(亿) | 募资净额(亿) | 股权登记日 | 缴款起 | 缴款止 | 上市日 | 除权日
300176 | 鸿特科技 | 380176 | 4.00 | 3.36 | 14417.31 | 4.84 | 4.76 | 2026-08-12 | 2026-08-13 | 2026-08-19 | 2026-09-02 | 2026-08-21
"""

VALUATION_ANALYSIS_MD = """# 估值分析
# Source: 东财 datacenter RPT_VALUEANALYSIS_DET
# Retrieved: 2026-09-29 19:30:00

日期 | 收盘价 | 涨跌幅% | 总市值(亿) | 流通市值(亿) | 总股本(亿股) | 流通股本(亿股) | PE(TTM) | PE(静) | PB(MRQ) | PCF(TTM) | PS(TTM) | PEG
2026-09-29 | 1235.58 | -0.67 | 15445.76 | 15445.76 | 12.50 | 12.50 | 18.97 | 18.76 | 6.15 | 12.97 | 8.92 | -4.58
2026-09-28 | 1243.88 | 0.56 | 15549.52 | 15549.52 | 12.50 | 12.50 | 19.09 | 18.89 | 6.19 | 13.06 | 8.98 | -4.61
"""

EXECUTIVE_HOLD_MD = """# 高管持股变动
# Source: 东财 datacenter RPT_EXECUTIVE_HOLD_DETAILS
# Retrieved: 2026-09-29 19:30:00

代码 | 简称 | 变动日期 | 姓名 | 职务 | 关系 | 变动股数(万股) | 均价(元) | 变动金额(万元) | 变动比例% | 变动后持股(万股) | 变动原因
600519 | 贵州茅台 | 2018-09-26 | 万波 | 高级管理人员 | 本人 | -0.07 | 725.92 | -50.81 | 0.00 | 0.00 | 二级市场买卖
603696 | 安记食品 | 2019-01-22 | 林肖芳 | 董事 | 本人 | -6920.00 | - | - | 41.19 | 36680.00 | 二级市场买卖
"""


class TestRefinancingValuationExecutiveParse:
    """Phase 15.02 — 再融资（增发/配股）+ 估值分析 + 高管持股 parser。"""

    def test_seo_rows_and_units(self):
        result = _parse_seo_detail(SEO_DETAIL_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "603014"
        assert row["name"] == "威高血净"
        assert row["seo_type"] == "定向增发"
        assert row["issue_num_wan"] == pytest.approx(27704.47)
        assert row["issue_price"] == pytest.approx(30.72)
        assert row["total_raise_yi"] == pytest.approx(85.11)
        assert row["net_raise_yi"] == pytest.approx(85.11)
        assert row["issue_date"] == "2026-09-15"
        assert row["listing_date"] == "2026-09-22"

    def test_rights_issue_rows_and_units(self):
        result = _parse_rights_issue(RIGHTS_ISSUE_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "300176"
        assert row["correcode"] == "380176"
        assert row["placing_ratio"] == pytest.approx(4.0)
        assert row["issue_price"] == pytest.approx(3.36)
        assert row["issue_num_wan"] == pytest.approx(14417.31)
        assert row["total_raise_yi"] == pytest.approx(4.84)
        assert row["equity_record_date"] == "2026-08-12"
        assert row["ex_dividend_date"] == "2026-08-21"

    def test_valuation_rows_and_units(self):
        result = _parse_valuation_analysis(VALUATION_ANALYSIS_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["trade_date"] == "2026-09-29"
        assert row["close_price"] == pytest.approx(1235.58)
        assert row["change_pct"] == pytest.approx(-0.67)
        assert row["total_mktcap_yi"] == pytest.approx(15445.76)
        assert row["total_shares_yi"] == pytest.approx(12.50)
        assert row["pe_ttm"] == pytest.approx(18.97)
        assert row["pb_mrq"] == pytest.approx(6.15)
        assert row["peg"] == pytest.approx(-4.58)

    def test_executive_hold_rows_and_units(self):
        result = _parse_executive_hold(EXECUTIVE_HOLD_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["person_name"] == "万波"
        assert row["position_name"] == "高级管理人员"
        assert row["relation"] == "本人"
        assert row["change_shares_wan"] == pytest.approx(-0.07)
        assert row["avg_price"] == pytest.approx(725.92)
        assert row["change_amount_wan"] == pytest.approx(-50.81)
        assert row["change_ratio_pct"] == pytest.approx(0.0)
        assert row["change_reason"] == "二级市场买卖"
        # 第二行：CHANGE_RATIO 已是百分数（41.19 而非 4119）
        assert result["items"][1]["change_ratio_pct"] == pytest.approx(41.19)
        assert result["items"][1]["avg_price"] is None  # "-" → None

    def test_registered_structured(self):
        assert FEATURE_TABLE["seo_detail"]["parse"] is _parse_seo_detail
        assert FEATURE_TABLE["rights_issue"]["parse"] is _parse_rights_issue
        assert FEATURE_TABLE["valuation_analysis"]["parse"] is _parse_valuation_analysis
        assert FEATURE_TABLE["executive_hold"]["parse"] is _parse_executive_hold

    def test_empty(self):
        for parser in (
            _parse_seo_detail,
            _parse_rights_issue,
            _parse_valuation_analysis,
            _parse_executive_hold,
        ):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 15.03: 孤儿 feature 收口（增减持 / 宏观总览 / 个股信息面板） ─────────

INSIDER_CHART_MD = """# 增减持

数据日期: 2026-09-29

共 2 条记录
公告日期 | 证券代码 | 证券简称 | 变动人 | 职务 | 变动方向 | 变动股数(万股) | 成交均价(元) | 变动后持股(万股) | 变动原因
  2026-09-26 | 600519 | 贵州茅台 | 张三 | 高级管理人员 | 增持 | 0.70 | 1450.00 | 1.20 | 二级市场买卖
  2026-09-25 | 000001 | 平安银行 | 李四 | 董事 | 减持 | -5.00 | 12.30 | 8.00 | 竞价交易
"""

MACRO_OVERVIEW_MD = """# 宏观总览
# Source: akshare macro_china_gdp / cpi_monthly / enterprise_boom_index
# Retrieved: 2026-09-29 20:00:00

指标 | 最新值 | 期间
GDP累计(亿元) | 695704 | 2026年第1-2季度
GDP同比% | 4.70 | 2026年第1-2季度
CPI最新读数% | 0.30 | 2026-08-01
企业景气指数 | 109.5 | 2026年第2季度
"""

STOCK_INFO_PANEL_MD = """# 个股信息面板
# Retrieved: 2026-09-29 20:00:00

## 财务摘要
指标 | 数值(亿) | 同比%
营业总收入 | 922.78 | -46.40
归母净利润 | 445.17 | -45.90

## 股东变动
股东 | 变动数量 | 交易均价 | 剩余股份 | 变动期间 | 变动途径
中国贵州茅台酒厂有限责任公司 | 增持4.16万 | 1450.00 | 120000 | 2026-09-01~2026-09-26 | 二级市场

## 基金持仓
基金 | 持股% | 市值(亿)
招商中证白酒指数C | 0.36 | 54.09

## 分红
日期 | 派息(元) | 状态
2026-06-22 | 280.242 | 实施
"""


class TestOrphanClosureParse:
    """Phase 15.03 — 三个孤儿 feature 转结构化（§13 #8 收口）。"""

    def test_insider_chart_rows(self):
        result = _parse_insider_chart(INSIDER_CHART_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["notice_date"] == "2026-09-26"
        assert row["code"] == "600519"
        assert row["person"] == "张三"
        assert row["position"] == "高级管理人员"
        assert row["direction"] == "增持"
        assert row["change_shares"] == pytest.approx(0.70)
        assert row["avg_price"] == pytest.approx(1450.00)
        assert row["hold_after"] == pytest.approx(1.20)
        assert row["reason"] == "二级市场买卖"
        assert result["items"][1]["change_shares"] == pytest.approx(-5.00)

    def test_macro_overview_rows(self):
        result = _parse_macro_overview(MACRO_OVERVIEW_MD, TICKER, DATE, {})
        assert result["total"] == 4
        by_metric = {it["metric"]: it for it in result["items"]}
        assert by_metric["GDP同比%"]["value"] == pytest.approx(4.70)
        assert by_metric["GDP同比%"]["period"] == "2026年第1-2季度"
        assert by_metric["CPI最新读数%"]["value"] == pytest.approx(0.30)
        assert by_metric["企业景气指数"]["value"] == pytest.approx(109.5)

    def test_stock_info_panel_sections(self):
        result = _parse_stock_info_panel(STOCK_INFO_PANEL_MD, TICKER, DATE, {})
        fin = result["financial"]["items"]
        assert fin[0] == {"metric": "营业总收入", "value_yi": pytest.approx(922.78), "yoy_pct": pytest.approx(-46.40)}
        sh = result["shareholder"]["items"][0]
        assert sh["name"] == "中国贵州茅台酒厂有限责任公司"
        assert sh["change"] == "增持4.16万"  # 上游为预格式化文本，保持原样
        assert sh["method"] == "二级市场"
        assert result["fund"]["items"][0]["pct"] == pytest.approx(0.36)
        assert result["fund"]["items"][0]["value_yi"] == pytest.approx(54.09)
        assert result["dividend"]["items"][0]["dividend"] == pytest.approx(280.242)
        assert result["dividend"]["items"][0]["status"] == "实施"

    def test_stock_info_panel_empty_sections(self):
        result = _parse_stock_info_panel("# 个股信息面板 | 暂无数据", TICKER, DATE, {})
        assert result["financial"]["items"] == []
        assert result["dividend"]["items"] == []

    def test_registered_structured(self):
        assert FEATURE_TABLE["insider_change_chart"]["parse"] is _parse_insider_chart
        assert FEATURE_TABLE["macro_overview"]["parse"] is _parse_macro_overview
        assert FEATURE_TABLE["stock_info_panel"]["parse"] is _parse_stock_info_panel

    def test_empty(self):
        for parser in (_parse_insider_chart, _parse_macro_overview):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 16.01: 公司大事（重大合同 + 并购重组，东财 datacenter） ─────────────

MAJOR_CONTRACT_MD = """# 重大合同
# Source: 东财 datacenter RPTA_WEB_ZDHT_LIST
# Retrieved: 2026-09-30 12:00:00

代码 | 简称 | 合同类型 | 合同名称 | 对手方 | 对手方关系 | 签约方 | 签约方关系 | 合同金额(亿) | 披露日期
300209 | 行云科技 | 销售合同 | 销售合同 | VF客户 | 无关联关系 | 深圳市行云控股有限责任公司 | 全资子公司 | 2.39 | 2026-09-30
300209 | 行云科技 | 服务/劳务合同 | 算力服务合同 | SA供应商 | 无关联关系 | 行云科技股份有限公司 | 公司本身 | - | 2026-09-23
"""

MNA_ACTIVITY_MD = """# 并购重组
# Source: 东财 datacenter RPTA_WEB_BGCZMX
# Retrieved: 2026-09-30 12:00:00

代码 | 简称 | 标的资产 | 标的方 | 受让方 | 标的类型 | 交易金额(万元) | 进度 | 转让方式 | 首次公告日 | 最新公告日
002727 | 一心堂 | 春城慧谷小区门店 | 马贵琼 | 一心堂药业集团股份有限公司 | 资产 | 523.66 | 实施完成 | 协议转让 | 2025-07-26 | 2026-04-17
"""


class TestCorporateEventsParse:
    """Phase 16.01 — 公司大事（重大合同/并购重组）parser。"""

    def test_major_contract_rows_and_units(self):
        result = _parse_major_contract(MAJOR_CONTRACT_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "300209"
        assert row["name"] == "行云科技"
        assert row["contract_type"] == "销售合同"
        assert row["counterparty"] == "VF客户"
        assert row["signatory_rel"] == "全资子公司"
        assert row["amount_yi"] == pytest.approx(2.39)
        assert row["notice_date"] == "2026-09-30"
        assert result["items"][1]["amount_yi"] is None  # "-" → None

    def test_mna_rows_and_units(self):
        result = _parse_mna_activity(MNA_ACTIVITY_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "002727"
        assert row["target_asset"] == "春城慧谷小区门店"
        assert row["object_type"] == "资产"
        assert row["amount_wan"] == pytest.approx(523.66)  # 万元原值
        assert row["progress"] == "实施完成"
        assert row["transfer_method"] == "协议转让"
        assert row["first_notice_date"] == "2025-07-26"
        assert row["notice_date"] == "2026-04-17"

    def test_registered_structured(self):
        assert FEATURE_TABLE["major_contract"]["parse"] is _parse_major_contract
        assert FEATURE_TABLE["mna_activity"]["parse"] is _parse_mna_activity

    def test_empty(self):
        assert _parse_major_contract("", TICKER, DATE, {})["items"] == []
        assert _parse_mna_activity("", TICKER, DATE, {})["items"] == []


# ── Phase 16.02: 委托理财 + 预约披露（东财 datacenter） ────────────────────────

WEALTH_MGMT_MD = """# 委托理财明细
# Source: 东财 datacenter RPTA_WEB_WTLCMX
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 委托方 | 产品类型 | 投入金额(万元) | 进度 | 资金来源 | 关联关系 | 披露日期
603190 | 亚通精工 | 烟台亚通精工机械股份有限公司 | 招商银行结构性存款 | 4000.00 | 实施中 | 募集资金 | 公司本身 | 2026-10-01
"""

WEALTH_MGMT_STAT_MD = """# 委托理财统计 | 2025
# Source: 东财 datacenter RPTA_WEB_WTLCTJ
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 年度 | 理财金额(万) | 理财收益(万) | 理财次数 | 净利润(万) | 净资产(万) | 理财金额占净资产比% | 理财收益占净利润比% | 行业
600998 | 九州通 | 2025 | 2949042.20 | - | 53 | 225486.39 | 3686768.51 | 79.99 | - | 医药商业
"""

DISCLOSURE_MD = """# 预约披露
# Source: 东财 datacenter RPT_PUBLIC_BS_APPOIN
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 报告类型 | 报告期 | 首次预约 | 最新预约 | 实际披露日 | 剩余天数 | 状态
600519 | 贵州茅台 | 2026年 三季报 | 2026-09-30 | 2026-10-31 | 2026-10-31 | - | 30 | 未披露
600519 | 贵州茅台 | 2026年 半年报 | 2026-06-30 | 2026-08-15 | 2026-08-15 | 2026-08-15 | - | 已披露
"""


class TestWealthDisclosureParse:
    """Phase 16.02 — 委托理财（明细/统计）+ 预约披露 parser。"""

    def test_wealth_mgmt_rows_and_units(self):
        result = _parse_wealth_mgmt(WEALTH_MGMT_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "603190"
        assert row["product"] == "招商银行结构性存款"
        assert row["amount_wan"] == pytest.approx(4000.0)  # 万元原值
        assert row["progress"] == "实施中"
        assert row["source_funds"] == "募集资金"
        assert row["notice_date"] == "2026-10-01"

    def test_wealth_mgmt_stat_rows_and_units(self):
        result = _parse_wealth_mgmt_stat(WEALTH_MGMT_STAT_MD, TICKER, DATE, {})
        assert result["year"] == "2025"
        row = result["items"][0]
        assert row["code"] == "600998"
        assert row["amount_wan"] == pytest.approx(2949042.20)
        assert row["income_wan"] is None  # "-" → None
        assert row["amount_ratio_pct"] == pytest.approx(79.99)  # 已是百分数

    def test_disclosure_rows(self):
        result = _parse_disclosure_appoint(DISCLOSURE_MD, TICKER, DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["report_type"] == "2026年 三季报"
        assert row["report_date"] == "2026-09-30"
        assert row["appoint_date"] == "2026-10-31"
        assert row["actual_date"] == "-"
        assert row["residual_days"] == pytest.approx(30)
        assert row["state"] == "未披露"
        assert result["items"][1]["state"] == "已披露"

    def test_registered_structured(self):
        assert FEATURE_TABLE["wealth_mgmt"]["parse"] is _parse_wealth_mgmt
        assert FEATURE_TABLE["wealth_mgmt_stat"]["parse"] is _parse_wealth_mgmt_stat
        assert FEATURE_TABLE["disclosure_appoint"]["parse"] is _parse_disclosure_appoint

    def test_empty(self):
        for parser in (_parse_wealth_mgmt, _parse_wealth_mgmt_stat, _parse_disclosure_appoint):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 16.03: 关联交易 + 期权龙虎榜（东财 datacenter） ──────────────────────

RELATED_TRADE_MD = """# 关联交易
# Source: 东财 datacenter RPT_RELATED_TRADE
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 关联方 | 关联关系 | 是否控制方 | 交易方式 | 交易金额(万元) | 币种 | 起始日 | 截止日 | 公告日期
600519 | 贵州茅台 | 上海贵州茅台实业有限公司 | 兄弟公司 | 否 | 接受劳务 | 5.70 | 人民币 | - | 2026-06-30 | 2026-08-15
"""

OPTION_BILLBOARD_MD = """# 期权龙虎榜 | 159919 | 2026-09-30
# Source: 东财 datacenter RPT_IF_BILLBOARD_TD
# Retrieved: 2026-10-01 12:00:00

榜单 | 排名 | 会员 | 数值(张) | 变动 | 净值 | 占比%
认购持仓量 | 1 | 招商证券 | 22244 | 717 | 14132 | 10.17
认沽交易量 | 1 | 中信期货 | 48858 | -20945 | - | 11.83
"""


class TestRelatedOptionParse:
    """Phase 16.03 — 关联交易 + 期权龙虎榜 parser。"""

    def test_related_trade_rows_and_units(self):
        result = _parse_related_trade(RELATED_TRADE_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["related_party"] == "上海贵州茅台实业有限公司"
        assert row["relation"] == "兄弟公司"
        assert row["is_controller"] == "否"
        assert row["trade_way"] == "接受劳务"
        assert row["amount_wan"] == pytest.approx(5.70)  # 万元原值
        assert row["end_date"] == "2026-06-30"
        assert row["notice_date"] == "2026-08-15"

    def test_option_billboard_rows(self):
        result = _parse_option_billboard(OPTION_BILLBOARD_MD, TICKER, DATE, {})
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        call_pos = result["items"][0]
        assert call_pos["board"] == "认购持仓量"
        assert call_pos["member"] == "招商证券"
        assert call_pos["value"] == pytest.approx(22244)
        assert call_pos["ratio_pct"] == pytest.approx(10.17)
        put_vol = result["items"][1]
        assert put_vol["board"] == "认沽交易量"
        assert put_vol["change"] == pytest.approx(-20945)
        assert put_vol["net"] is None  # "-" → None

    def test_registered_structured(self):
        assert FEATURE_TABLE["related_trade"]["parse"] is _parse_related_trade
        assert FEATURE_TABLE["option_billboard"]["parse"] is _parse_option_billboard

    def test_empty(self):
        for parser in (_parse_related_trade, _parse_option_billboard):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 16.04: 转融通（个股出借明细/月度统计/费率，东财 datacenter） ──────────

LENDING_DETAIL_MD = """# 转融通出借明细
# Source: 东财 datacenter RPT_REFINANCE_TRAN_DEL（转融券业务 2024-09-30 终止，历史数据）
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 交易日期 | 期初出借(万股) | 期末出借(万股) | 出借余额(万元) | 收盘价 | 涨跌幅%
600519 | 贵州茅台 | 2024-09-25 | 6.20 | 6.20 | 8673.80 | 1399.00 | 1.92
"""

LENDING_MONTHLY_MD = """# 转融通月度统计
# Source: 东财 datacenter RPT_MONTHLY_STATISTICS
# Retrieved: 2026-10-01 12:00:00

月份 | 转融资成交(亿) | 转融资偿还(亿) | 转融资余额(亿) | 转融券余额(亿) | 总保证金(亿) | 平均保证金比例% | 最低保证金比例% | 上证指数
202608 | 256.40 | 225.80 | 1522.20 | 0.00 | 180.82 | 11.78 | 5.03 | 3986.30
"""

LENDING_RATE_MD = """# 转融资费率
# Source: 东财 datacenter RPT_REFINANCE_ANNUALIZED_RATE
# Retrieved: 2026-10-01 12:00:00

日期 | 3天% | 7天% | 14天% | 28天% | 182天%
2026-09-30 | 3.50 | 3.60 | 3.70 | 3.80 | 4.00
"""


class TestLendingParse:
    """Phase 16.04 — 转融通三表 parser（数量万股/余额万元互证）。"""

    def test_lending_detail_rows_and_units(self):
        result = _parse_lending_detail(LENDING_DETAIL_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["trade_date"] == "2024-09-25"
        assert row["beg_balance_wan"] == pytest.approx(6.2)  # 万股
        assert row["balance_wan"] == pytest.approx(8673.8)  # 万元（6.2 万股×1399 元互证）
        assert row["close_price"] == pytest.approx(1399.0)
        assert row["change_pct"] == pytest.approx(1.92)  # 已是百分数

    def test_lending_monthly_rows_and_units(self):
        result = _parse_lending_monthly(LENDING_MONTHLY_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["month"] == "202608"
        assert row["fin_balance_yi"] == pytest.approx(1522.2)  # 亿元原值
        assert row["sl_balance_yi"] == pytest.approx(0.0)  # 转融券已终止
        assert row["avg_deposit_ratio_pct"] == pytest.approx(11.78)  # 已是百分数
        assert row["sh_index"] == pytest.approx(3986.3)

    def test_lending_rate_rows(self):
        result = _parse_lending_rate(LENDING_RATE_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["trade_date"] == "2026-09-30"
        assert row["rate3_pct"] == pytest.approx(3.5)  # 已换算百分数
        assert row["rate182_pct"] == pytest.approx(4.0)

    def test_registered_structured(self):
        assert FEATURE_TABLE["lending_detail"]["parse"] is _parse_lending_detail
        assert FEATURE_TABLE["lending_monthly"]["parse"] is _parse_lending_monthly
        assert FEATURE_TABLE["lending_rate"]["parse"] is _parse_lending_rate

    def test_empty(self):
        for parser in (_parse_lending_detail, _parse_lending_monthly, _parse_lending_rate):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 17.01: 停复牌 + 公司证券投资（东财 datacenter） ──────────────────────

SUSPEND_RESUME_MD = """# 停复牌 | 2026-09-30
# Source: 东财 datacenter RPT_CUSTOM_SUSPEND_DATA_INTERFACE
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 市场 | 停牌日 | 停牌开始 | 复牌时间 | 停牌期限 | 停牌原因 | 预计复牌日
603183 | 建研院 | 上交所主板 | 2026-09-30 | 2026-09-30 09:30 | - | 连续停牌 | 刊登重要公告 | -
001246 | 力勤资源 | 深交所主板 | 2026-09-30 | 2026-09-30 09:34 | 2026-09-30 09:44 | 盘中停牌 | 交易异常波动 | -
"""

STOCK_INVESTMENT_MD = """# 公司证券投资 | 2026-06-30
# Source: 东财 datacenter RPTA_WEB_ZQTZTJ
# Retrieved: 2026-10-01 12:00:00

代码 | 简称 | 报告期 | 证券个数 | 收益合计(亿) | 期末市值合计(亿) | 净利润(亿) | 净利润同比% | 证券投资占净资产比%
000776 | 广发证券 | 2026-06-30 | 11 | 140.22 | 4828.07 | 116.52 | 80.10 | 40.47
"""


class TestSuspendInvestParse:
    """Phase 17.01 — 停复牌 + 公司证券投资 parser。"""

    def test_suspend_resume_rows(self):
        result = _parse_suspend_resume(SUSPEND_RESUME_MD, TICKER, DATE, {})
        assert result["report_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "603183"
        assert row["market"] == "上交所主板"
        assert row["suspend_date"] == "2026-09-30"
        assert row["suspend_start"] == "2026-09-30 09:30"
        assert row["resume_time"] == "-"
        assert row["expire"] == "连续停牌"
        assert row["reason"] == "刊登重要公告"
        # 第二行：盘中停牌有复牌时间
        assert result["items"][1]["expire"] == "盘中停牌"
        assert result["items"][1]["resume_time"] == "2026-09-30 09:44"

    def test_stock_investment_rows_and_units(self):
        result = _parse_stock_investment(STOCK_INVESTMENT_MD, TICKER, DATE, {})
        assert result["total"] == 1
        row = result["items"][0]
        assert row["code"] == "000776"
        assert row["report_date"] == "2026-06-30"
        assert row["security_count"] == pytest.approx(11)
        assert row["income_yi"] == pytest.approx(140.22)  # 亿元
        assert row["market_value_yi"] == pytest.approx(4828.07)
        assert row["net_profit_yi"] == pytest.approx(116.52)
        assert row["profit_yoy_pct"] == pytest.approx(80.10)  # 已是百分数
        assert row["ratio_pct"] == pytest.approx(40.47)

    def test_registered_structured(self):
        assert FEATURE_TABLE["suspend_resume"]["parse"] is _parse_suspend_resume
        assert FEATURE_TABLE["stock_investment"]["parse"] is _parse_stock_investment

    def test_empty(self):
        for parser in (_parse_suspend_resume, _parse_stock_investment):
            assert parser("", TICKER, DATE, {})["items"] == []


# ── Phase 17.04: 业绩报表（实际披露业绩，东财 datacenter） ─────────────────────

EARNINGS_REPORT_MD = """# 业绩报表
# Source: 东财 datacenter RPT_LICO_FN_CPD
# Retrieved: 2026-10-02 02:00:00

代码 | 简称 | 报告期 | 营收(亿) | 营收同比% | 净利(亿) | 净利同比% | EPS | BPS | ROE% | 毛利率% | 分配预案 | 公告日
600519 | 贵州茅台 | 2026-06-30 | 922.78 | 1.30 | 445.17 | -1.95 | 35.57 | 200.99 | 16.75 | 89.56 | 不分配不转增 | 2026-08-15
601398 | 工商银行 | 2026-06-30 | 4658.59 | 9.08 | 1736.82 | 3.32 | 0.47 | 11.12 | 4.32 | - | 10派1.511元(含税) | 2026-08-29
"""


class TestEarningsReportParse:
    """Phase 17.04 — 业绩报表 parser（实际披露业绩）。"""

    def test_rows_and_units(self):
        result = _parse_earnings_report(EARNINGS_REPORT_MD, TICKER, DATE, {})
        assert result["report_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["report_date"] == "2026-06-30"
        assert row["revenue_yi"] == pytest.approx(922.78)  # 亿元
        assert row["revenue_yoy_pct"] == pytest.approx(1.30)  # 已是百分数
        assert row["net_profit_yi"] == pytest.approx(445.17)
        assert row["profit_yoy_pct"] == pytest.approx(-1.95)
        assert row["eps"] == pytest.approx(35.57)  # 元
        assert row["bps"] == pytest.approx(200.99)
        assert row["roe_pct"] == pytest.approx(16.75)
        assert row["gross_margin_pct"] == pytest.approx(89.56)
        assert row["dividend_plan"] == "不分配不转增"
        assert row["notice_date"] == "2026-08-15"
        # 银行无毛利率 → None
        assert result["items"][1]["gross_margin_pct"] is None

    def test_registered_structured(self):
        assert FEATURE_TABLE["earnings_report"]["parse"] is _parse_earnings_report

    def test_empty(self):
        assert _parse_earnings_report("", TICKER, DATE, {})["items"] == []


# ── Phase 17.05: 核心题材（东财 F10 CoreConception：所属板块 + 核心题材） ─────────

CORE_THEMES_MD = """# 核心题材 | 600519
# Source: 东财 F10 CoreConception
# Retrieved: 2026-10-02 03:00:00

## 所属板块
板块 | 精准匹配 | 板块排名
食品饮料 | 否 | 1
MSCI中国 | 否 | 14
白酒 | 是 | 2

## 核心题材
题材 | 分类 | 内容
经营范围 | 经营范围 | 茅台酒及系列酒的生产与销售；饮料、食品、包装材料的生产、销售；防伪技术开发、信息产业相关技术的研制与开发；酒店经营管理、住宿、餐饮、娱乐、洗浴及停车场管理服务。
主营业务 | 主营业务 | 茅台酒及系列酒的生产与销售。
"""


class TestCoreThemesParse:
    """Phase 17.05 — 核心题材 parser（东财 F10 双节：boards / themes）。"""

    def test_dual_section_rows(self):
        result = _parse_core_themes(CORE_THEMES_MD, TICKER, DATE, {})
        assert result["boards"]["total"] == 3
        assert result["themes"]["total"] == 2
        b = result["boards"]["items"][0]
        assert b["board_name"] == "食品饮料"
        assert b["is_precise"] == "否"
        assert b["board_rank"] == pytest.approx(1)
        assert result["boards"]["items"][2]["is_precise"] == "是"
        t = result["themes"]["items"][0]
        assert t["keyword"] == "经营范围"
        assert t["classification"] == "经营范围"
        assert t["content"].startswith("茅台酒及系列酒")

    def test_header_rows_skipped(self):
        result = _parse_core_themes(CORE_THEMES_MD, TICKER, DATE, {})
        names = [b["board_name"] for b in result["boards"]["items"]]
        assert "板块" not in names
        assert "题材" not in [t["keyword"] for t in result["themes"]["items"]]

    def test_registered_structured(self):
        assert FEATURE_TABLE["core_themes"]["parse"] is _parse_core_themes

    def test_empty(self):
        result = _parse_core_themes("", TICKER, DATE, {})
        assert result["boards"]["items"] == []
        assert result["themes"]["items"] == []


# ── Phase 17.06: 涨停板行情（东财 push2ex 五池） ─────────────────────────────

ZT_POOL_MD = """# 涨停股池 | 2026-09-30
# Source: 东财 push2ex 涨停板行情
# Retrieved: 2026-10-02 12:00:00

序号 | 代码 | 名称 | 最新价 | 涨跌幅 | 成交额 | 流通市值 | 总市值 | 换手率 | 封板资金 | 首次封板 | 最后封板 | 炸板次数 | 连板数 | 涨停统计 | 所属行业
1 | 002058 | 紫竹高科 | 20.20 | 10.02 | 0.51 | 28.96 | 28.98 | 1.77 | 0.69 | 09:25:00 | 09:25:00 | 0 | 2 | 2天2板 | 电池
2 | 002242 | 九阳股份 | 12.50 | 10.04 | 4.37 | 95.22 | 95.38 | 4.59 | 1.65 | 09:25:00 | 09:49:30 | 1 | 3 | 3天3板 | 小家电
"""

DT_POOL_MD = """# 跌停股池 | 2026-09-30
# Source: 东财 push2ex 涨停板行情

序号 | 代码 | 名称 | 最新价 | 涨跌幅 | 成交额 | 流通市值 | 总市值 | 动态市盈率 | 换手率 | 封单资金 | 最后封板 | 板上成交额 | 连续跌停 | 开板次数 | 所属行业
1 | 600156 | 华升股份 | 7.35 | -10.04 | 3.14 | 29.56 | 29.56 | -61.57 | 10.54 | 0.05 | 14:07:31 | 0.93 | 1 | 15 | 纺织制造
"""

CX_POOL_MD = """# 次新股池 | 2026-09-30
# Source: 东财 push2ex 涨停板行情

序号 | 代码 | 名称 | 最新价 | 涨停价 | 涨跌幅 | 成交额 | 流通市值 | 总市值 | 换手率 | 开板几日 | 开板日期 | 上市日期 | 是否新高 | 涨停统计 | 所属行业
1 | 001246 | N力勤 | 65.09 | - | 206.59 | 83.45 | 102.40 | 1125.29 | 74.93 | 1 | 2026-09-30 | 2026-09-30 | 否 | 0天0板 | 能源金属
"""


class TestLimitPoolParse:
    """Phase 17.06 — 涨停板行情 parser（东财 push2ex 五池）。"""

    def test_zt_rows_and_units(self):
        result = _parse_limit_pool(ZT_POOL_MD, "000000", "2026-09-30", {})
        assert result["pool"] == "zt_pool"
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "002058"
        assert row["name"] == "紫竹高科"
        assert row["price"] == pytest.approx(20.20)  # 元
        assert row["change_pct"] == pytest.approx(10.02)  # 已是百分数
        assert row["amount_yi"] == pytest.approx(0.51)  # 亿元
        assert row["float_mv_yi"] == pytest.approx(28.96)
        assert row["seal_fund_yi"] == pytest.approx(0.69)
        assert row["first_seal_time"] == "09:25:00"
        assert row["last_seal_time"] == "09:25:00"
        assert row["break_count"] == pytest.approx(0)
        assert row["board_count"] == pytest.approx(2)
        assert row["zt_stat"] == "2天2板"
        assert row["industry"] == "电池"

    def test_dt_rows(self):
        result = _parse_limit_pool(DT_POOL_MD, "000000", "2026-09-30", {})
        assert result["pool"] == "dt_pool"
        row = result["items"][0]
        assert row["pe"] == pytest.approx(-61.57)
        assert row["down_days"] == pytest.approx(1)
        assert row["open_count"] == pytest.approx(15)
        assert row["board_amount_yi"] == pytest.approx(0.93)

    def test_cx_rows_and_sentinel(self):
        result = _parse_limit_pool(CX_POOL_MD, "000000", "2026-09-30", {})
        assert result["pool"] == "cx_pool"
        row = result["items"][0]
        assert row["open_days"] == pytest.approx(1)
        assert row["open_date"] == "2026-09-30"
        assert row["ipo_date"] == "2026-09-30"
        assert row["is_new_high"] == "否"
        assert row["limit_price"] is None  # 哨兵大数/空 → 数值列 None

    def test_registered_structured(self):
        for f in ("zt_pool", "dt_pool", "zb_pool", "qs_pool", "cx_pool"):
            assert FEATURE_TABLE[f]["parse"] is _parse_limit_pool

    def test_empty(self):
        result = _parse_limit_pool("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.07: 千股千评（东财 datacenter RPT_DMSK_TS_STOCKNEW） ─────────────

STOCK_COMMENT_MD = """# 千股千评 | 2026-09-30
# Source: 东财 datacenter RPT_DMSK_TS_STOCKNEW
# Retrieved: 2026-10-02 12:50:12

代码 | 简称 | 最新价 | 涨跌幅 | 换手率 | 市盈率 | 主力成本 | 机构参与度 | 综合得分 | 目前排名 | 上升 | 关注指数
603259 | 药明康德 | 167.34 | 4.16 | 1.82 | 22.92 | 165.55 | 48.95 | 82.95 | 1 | 98 | 82.80
600519 | 贵州茅台 | 1258.62 | 1.86 | 0.31 | 17.67 | 1251.53 | 57.49 | 78.00 | 22 | 18 | 94.80
"""


class TestStockCommentParse:
    """Phase 17.07 — 千股千评 parser（东财 datacenter，市场/个股同构）。"""

    def test_rows_and_fields(self):
        result = _parse_stock_comment(STOCK_COMMENT_MD, "000000", "2026-09-30", {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "603259"
        assert row["name"] == "药明康德"
        assert row["close_price"] == pytest.approx(167.34)
        assert row["change_pct"] == pytest.approx(4.16)
        assert row["turnover_pct"] == pytest.approx(1.82)
        assert row["pe_dynamic"] == pytest.approx(22.92)
        assert row["prime_cost"] == pytest.approx(165.55)
        assert row["org_participate_pct"] == pytest.approx(48.95)
        assert row["total_score"] == pytest.approx(82.95)
        assert row["rank"] == pytest.approx(1)
        assert row["rank_up"] == pytest.approx(98)
        assert row["focus"] == pytest.approx(82.80)

    def test_header_row_skipped(self):
        result = _parse_stock_comment(STOCK_COMMENT_MD, "000000", "2026-09-30", {})
        codes = [r["code"] for r in result["items"]]
        assert codes == ["603259", "600519"]  # header 未混入

    def test_registered_structured(self):
        assert FEATURE_TABLE["stock_comment"]["parse"] is _parse_stock_comment

    def test_empty(self):
        result = _parse_stock_comment("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.08: 指数成分股（东财 datacenter RPT_INDEX_TS_COMPONENT） ─────────

INDEX_CONST_MD = """# 沪深300成分股 | 2026-09-30
# Source: 东财 datacenter RPT_INDEX_TS_COMPONENT
# Retrieved: 2026-10-02 13:31:35

序号 | 代码 | 简称 | 最新价 | 涨跌幅 | 权重 | 所属行业 | 地区 | 每股收益 | 每股净资产 | 净资产收益率 | 总股本(亿股) | 流通股本(亿股) | 流通市值(亿元)
1 | 300308 | 中际旭创 | 808.44 | -0.56 | 3.67 | 通信设备 | 烟台市 | 12.31 | 35.74 | 37.62 | 11.78 | 11.10 | 8973.17
2 | 600519 | 贵州茅台 | 1258.62 | 1.86 | 3.13 | 白酒Ⅱ | 遵义市 | 35.57 | 200.99 | 16.75 | 12.50 | 12.50 | 15733.78
"""

INDEX_CONST_NO_WEIGHT_MD = """# 北证50成分股 | 2026-09-30
# Source: 东财 datacenter RPT_INDEX_TS_COMPONENT

序号 | 代码 | 简称 | 最新价 | 涨跌幅 | 权重 | 所属行业 | 地区 | 每股收益 | 每股净资产 | 净资产收益率 | 总股本(亿股) | 流通股本(亿股) | 流通市值(亿元)
1 | 920185 | 贝特瑞 | 20.65 | 1.52 | - | 电池 | 深圳市 | 0.34 | 11.20 | 2.97 | 11.38 | 11.19 | 231.17
"""


class TestIndexConstituentsParse:
    """Phase 17.08 — 指数成分股 parser（东财 datacenter，13 宽基指数）。"""

    def test_rows_and_fields(self):
        result = _parse_index_constituents(INDEX_CONST_MD, "000000", "", {})
        assert result["index"] == 1
        assert result["index_name"] == "沪深300"
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "300308"
        assert row["name"] == "中际旭创"
        assert row["close"] == pytest.approx(808.44)
        assert row["change_pct"] == pytest.approx(-0.56)
        assert row["weight"] == pytest.approx(3.67)
        assert row["industry"] == "通信设备"
        assert row["region"] == "烟台市"
        assert row["eps"] == pytest.approx(12.31)
        assert row["bps"] == pytest.approx(35.74)
        assert row["roe"] == pytest.approx(37.62)
        assert row["total_shares"] == pytest.approx(11.78)
        assert row["free_shares"] == pytest.approx(11.10)
        assert row["free_cap"] == pytest.approx(8973.17)

    def test_no_weight_sentinel(self):
        result = _parse_index_constituents(INDEX_CONST_NO_WEIGHT_MD, "000000", "", {})
        assert result["index"] == 10
        assert result["index_name"] == "北证50"
        row = result["items"][0]
        assert row["weight"] is None  # 无权重指数的权重列「-」→ None
        assert row["free_cap"] == pytest.approx(231.17)

    def test_index_from_params_when_title_missing(self):
        md = INDEX_CONST_MD.split("\n", 1)[1]  # 去掉标题行
        result = _parse_index_constituents(md, "000000", "", {"index": 1})
        assert result["index"] == 1

    def test_registered_structured(self):
        assert FEATURE_TABLE["index_constituents"]["parse"] is _parse_index_constituents

    def test_empty(self):
        result = _parse_index_constituents("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.09: 一致行动人（东财 datacenter RPTA_WEB_YZXDRINDEX） ─────────────

CONCERTED_MD = """# 一致行动人 | 600679
# Source: 东财 datacenter RPTA_WEB_YZXDRINDEX
# Retrieved: 2026-10-02 13:58:16

代码 | 简称 | 一致行动人 | 股东排名 | 持股数量(股) | 持股比例 | 持股数量变动(股) | 行业 | 公告日期 | 数据日期
600679 | 上海凤凰 | 上海市金山区国有资产监督管理委员会,上海金山资本管理集团有限公司 | 第1,第4 | 125738629 | 25.39 | 0 | 摩托车及其他 | 2026-08-31 | 2026-06-30
600679 | 上海凤凰 | 江苏美乐投资有限公司,王翔宇,GUOTAI JUNAN SECURITIES(HONG KONG)LIMITED | 第2,第3,第5 | 89281144 | 18.02 | -99300 | 摩托车及其他 | 2026-08-31 | 2026-06-30
"""


class TestConcertedActionParse:
    """Phase 17.09 — 一致行动人 parser（东财 datacenter，报告期/个股同构）。"""

    def test_rows_and_fields(self):
        result = _parse_concerted_action(CONCERTED_MD, "600679", DATE, {})
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600679"
        assert row["name"] == "上海凤凰"
        assert row["shareholders"].startswith("上海市金山区国有资产监督管理委员会")
        assert row["rank"] == "第1,第4"
        assert row["hold_shares"] == pytest.approx(125738629)
        assert row["hold_pct"] == pytest.approx(25.39)
        assert row["share_change"] == pytest.approx(0)
        assert row["industry"] == "摩托车及其他"
        assert row["notice_date"] == "2026-08-31"
        assert row["end_date"] == "2026-06-30"

    def test_negative_change_kept(self):
        result = _parse_concerted_action(CONCERTED_MD, "600679", DATE, {})
        row = result["items"][1]
        assert row["share_change"] == pytest.approx(-99300)  # 减持为负
        assert row["rank"] == "第2,第3,第5"

    def test_registered_structured(self):
        assert FEATURE_TABLE["concerted_action"]["parse"] is _parse_concerted_action

    def test_empty(self):
        result = _parse_concerted_action("", "600679", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.10: 股东/高管增减持排名（东财 datacenter GDGGLB / GGGGLB） ────────

RANK_MD = """# 股东增减持排名 | 净增持 | 近一月 | 2026-09-30
# Source: 东财 datacenter RPTA_WEB_GDGGLB
# Retrieved: 2026-10-02 14:53:22

代码 | 简称 | 增减持金额(元) | 占流通市值比 | 增减持股数(股) | 增减持均价(元) | 交易次数
600673 | 东阳光 | 599902769 | 0.66 | 19164260 | 31.30 | 2
002203 | 海亮股份 | 588595348 | 1.51 | 30104600 | 19.55 | 2
"""

RANK_DECREASE_MD = """# 高管持股变动排名 | 净减持 | 近一年 | 2026-09-30
# Source: 东财 datacenter RPTA_WEB_GGGGLB

代码 | 简称 | 增减持金额(元) | 占流通市值比 | 增减持股数(股) | 增减持均价(元) | 交易次数
688012 | 中微公司 | -17029234562 | 5.67 | -48929251 | 348.04 | 10
"""

RANK_STOCK_MD = """# 股东增减持排名 | 600519 | 2026-09-30
# Source: 东财 datacenter RPTA_WEB_GDGGLB

代码 | 简称 | 增减持金额(元) | 占流通市值比 | 增减持股数(股) | 增减持均价(元) | 交易次数
600519 | 贵州茅台 | 2900036313 | 0.18 | 2003538 | 1447.46 | 2
"""


class TestHolderChangeRankParse:
    """Phase 17.10 — 股东/高管增减持排名 parser（口径/方向/区间自标题反解）。"""

    def test_rows_and_fields(self):
        result = _parse_holder_change_rank(RANK_MD, "000000", DATE, {})
        assert result["kind"] == "shareholder"
        assert result["kind_name"] == "股东增减持排名"
        assert result["direction"] == "净增持"
        assert result["period"] == "近一月"
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600673"
        assert row["name"] == "东阳光"
        assert row["amount"] == pytest.approx(599902769)
        assert row["free_cap_pct"] == pytest.approx(0.66)
        assert row["shares"] == pytest.approx(19164260)
        assert row["avg_price"] == pytest.approx(31.30)
        assert row["trades"] == pytest.approx(2)

    def test_executive_decrease_keeps_sign(self):
        result = _parse_holder_change_rank(RANK_DECREASE_MD, "000000", DATE, {})
        assert result["kind"] == "executive"
        assert result["direction"] == "净减持"
        row = result["items"][0]
        assert row["amount"] == pytest.approx(-17029234562)  # 减持为负
        assert row["shares"] == pytest.approx(-48929251)

    def test_per_stock_mode_no_direction(self):
        result = _parse_holder_change_rank(RANK_STOCK_MD, "600519", DATE, {})
        assert result["kind"] == "shareholder"
        assert result["direction"] == ""  # 个股模式标题无方向段
        assert result["period"] == ""
        assert result["items"][0]["code"] == "600519"

    def test_registered_structured(self):
        assert FEATURE_TABLE["holder_change_rank"]["parse"] is _parse_holder_change_rank

    def test_empty(self):
        result = _parse_holder_change_rank("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.11: 沪深港通（东财 datacenter DEAL_HISTORY / TOP10DEAL / NORTH_NETBUY） ──

HSGT_HISTORY_MD = """# 沪深港通成交历史 | 北向资金 | 2026-09-30
# Source: 东财 datacenter (沪深港通)

日期 | 当日成交净买额(亿元) | 买入成交额(亿元) | 卖出成交额(亿元) | 历史累计净买额(亿元) | 成交金额(亿元) | 领涨股 | 领涨股涨跌幅(%) | 指数收盘 | 指数涨跌幅(%) | 持股市值(亿元)
2026-09-30 | - | - | - | - | 2079.42 | 善水科技 | 20.01 | 3842.19 | 0.31 | -
2026-09-29 | - | - | - | - | 2129.16 | 新华传媒 | 10.06 | 3830.45 | 0.18 | -
"""

HSGT_HISTORY_GGT_MD = """# 沪深港通成交历史 | 港股通(深) | 2026-09-30
# Source: 东财 datacenter (沪深港通)

日期 | 当日成交净买额(亿元) | 买入成交额(亿元) | 卖出成交额(亿元) | 历史累计净买额(亿元) | 成交金额(亿元) | 领涨股 | 领涨股涨跌幅(%) | 指数收盘 | 指数涨跌幅(%) | 持股市值(亿元)
2026-09-30 | 17.69 | 128.40 | 110.71 | 22961.03 | 239.11 | 深演智能 | 20.00 | 24613.27 | 0.37 | 60008.33
"""

HSGT_TOP10_MD = """# 沪深港通十大成交股 | 沪股通 | 2026-09-30
# Source: 东财 datacenter (沪深港通)

排名 | 代码 | 简称 | 收盘价 | 涨跌幅(%) | 净买额(亿元) | 买入金额(亿元) | 卖出金额(亿元) | 成交金额(亿元) | 占成交比(%) | 换手率(%)
1 | 603259 | 药明康德 | 167.34 | 4.16 | - | - | - | 23.72 | 31.87 | 1.82
2 | 603986 | 兆易创新 | 353.90 | -3.72 | - | - | - | 15.58 | 18.02 | 3.61
"""

HSGT_NETBUY_MD = """# 北向资金净买额 | 日 | 2024-08-16
# Source: 东财 datacenter (沪深港通)

日期 | 净买额(亿元) | 沪股通净买额(亿元) | 深股通净买额(亿元) | 沪深300
2024-08-16 | -67.75 | -25.68 | -42.07 | 2879.43
2024-08-15 | 122.06 | 88.65 | 33.41 | 2877.36
"""


class TestHsgtFlowParse:
    """Phase 17.11 — 沪深港通 parser（成交历史/十大成交股/北向净买额三视图自标题反解）。"""

    def test_history_view(self):
        result = _parse_hsgt_flow(HSGT_HISTORY_MD, "000000", DATE, {})
        assert result["view"] == "history"
        assert result["scope"] == "北向资金"
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["trade_date"] == "2026-09-30"
        assert row["deal_amt"] == pytest.approx(2079.42)
        assert row["lead_stock"] == "善水科技"
        assert row["lead_change_pct"] == pytest.approx(20.01)
        assert row["net_buy"] is None  # 北向汇总口径净买额为「-」

    def test_history_ggt_view(self):
        result = _parse_hsgt_flow(HSGT_HISTORY_GGT_MD, "000000", DATE, {})
        assert result["scope"] == "港股通(深)"
        row = result["items"][0]
        assert row["net_buy"] == pytest.approx(17.69)
        assert row["hold_cap"] == pytest.approx(60008.33)

    def test_top10_view(self):
        result = _parse_hsgt_flow(HSGT_TOP10_MD, "000000", DATE, {})
        assert result["view"] == "top10"
        assert result["scope"] == "沪股通"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["rank"] == pytest.approx(1)
        assert row["code"] == "603259"
        assert row["name"] == "药明康德"
        assert row["change_pct"] == pytest.approx(4.16)
        assert row["deal_amt"] == pytest.approx(23.72)
        assert row["mutual_ratio"] == pytest.approx(31.87)

    def test_netbuy_view(self):
        result = _parse_hsgt_flow(HSGT_NETBUY_MD, "000000", DATE, {})
        assert result["view"] == "netbuy"
        assert result["scope"] == "日"
        row = result["items"][0]
        assert row["trade_date"] == "2024-08-16"
        assert row["net_buy"] == pytest.approx(-67.75)
        assert row["hgt_net_buy"] == pytest.approx(-25.68)
        assert row["sgt_net_buy"] == pytest.approx(-42.07)
        assert row["index_price"] == pytest.approx(2879.43)

    def test_registered_structured(self):
        assert FEATURE_TABLE["hsgt_flow"]["parse"] is _parse_hsgt_flow

    def test_empty(self):
        result = _parse_hsgt_flow("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0


# ── Phase 17.12: 国家队 / 重要机构持股（东财 gjdcg 域） ──

NATIONAL_SUMMARY_MD = """# 国家队持股概览 | 2026-06-30
# Source: 东财 datacenter (国家队持股)

主体 | 持股市值(亿元) | 占总市值比例(%)
合计 | 33320.49 | 100.00
证金持股 | 1897.90 | 5.70
汇金持股 | 31088.53 | 93.30
证金资管持股 | 334.05 | 1.00
外汇局持股 | - | 0.00
证金定制基金持股 | - | 0.00
"""

NATIONAL_STOCKS_MD = """# 国家队持有个股 | 2026-06-30
# Source: 东财 datacenter (国家队持股)

代码 | 简称 | 机构数 | 持股数(亿股) | 持股市值(亿元) | 持股比例(%) | 持股变动(亿股) | 市值变动(亿元) | 比例变动(pp)
601988 | 中国银行 | 3 | 1985.43 | 11356.67 | 61.62 | 0.00 | 0.00 | 0.00
601336 | 新华保险 | 5 | 10.66 | 636.20 | 34.18 | -0.40 | -44.81 | -1.30
"""

NATIONAL_INDUSTRY_MD = """# 国家队持股行业分布 | 2026-06-30
# Source: 东财 datacenter (国家队持股)

行业 | 平均持股比例(%) | 机构数 | 行业公司数 | 持股数(亿股) | 持股市值(亿元) | 行业总市值(亿元)
银行Ⅱ | 18.51 | 10 | 42 | 4757.53 | 29595.99 | 113953.36
证券Ⅱ | 14.21 | 7 | 49 | 104.27 | 1699.81 | 29456.92
"""

NATIONAL_ORGS_MD = """# 国家队持股机构统计 | 2026-06-30
# Source: 东财 datacenter (国家队持股)

机构名称 | 持仓股票数 | 持股数(亿股) | 持股市值(亿元) | 持股比例合计(%) | 持股变动(亿股) | 市值变动(亿元) | 平均持股比例(%)
全国社保基金一一五组合 | 19 | 1.44 | 78.62 | 20.95 | 0.88 | 60.19 | 1.10
基本养老保险基金八零二组合 | 20 | 4.85 | 109.72 | 31.07 | 2.71 | 44.31 | 1.55
"""


class TestNationalHoldParse:
    """Phase 17.12 — 国家队持股 parser（概览/个股/行业/机构四视图自标题反解）。"""

    def test_summary_view(self):
        result = _parse_national_hold(NATIONAL_SUMMARY_MD, "000000", DATE, {})
        assert result["view"] == "summary"
        assert result["trade_date"] == "2026-06-30"
        assert result["total"] == 6
        assert result["items"][0]["subject"] == "合计"
        assert result["items"][0]["hold_cap"] == pytest.approx(33320.49)
        assert result["items"][0]["cap_ratio_pct"] == pytest.approx(100.0)
        assert result["items"][1]["subject"] == "证金持股"
        assert result["items"][1]["cap_ratio_pct"] == pytest.approx(5.70)

    def test_stocks_view(self):
        result = _parse_national_hold(NATIONAL_STOCKS_MD, "000000", DATE, {})
        assert result["view"] == "stocks"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "601988"
        assert row["name"] == "中国银行"
        assert row["org_num"] == pytest.approx(3)
        assert row["shares"] == pytest.approx(1985.43)
        assert row["hold_cap"] == pytest.approx(11356.67)
        assert row["shares_ratio_pct"] == pytest.approx(61.62)
        row2 = result["items"][1]
        assert row2["cap_change"] == pytest.approx(-44.81)
        assert row2["ratio_change"] == pytest.approx(-1.30)

    def test_industry_view(self):
        result = _parse_national_hold(NATIONAL_INDUSTRY_MD, "000000", DATE, {})
        assert result["view"] == "industry"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["industry"] == "银行Ⅱ"
        assert row["avg_shares_ratio_pct"] == pytest.approx(18.51)
        assert row["hold_count"] == pytest.approx(10)
        assert row["industry_count"] == pytest.approx(42)
        assert row["industry_cap"] == pytest.approx(113953.36)

    def test_orgs_view(self):
        result = _parse_national_hold(NATIONAL_ORGS_MD, "000000", DATE, {})
        assert result["view"] == "orgs"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["holder"] == "全国社保基金一一五组合"
        assert row["hold_count"] == pytest.approx(19)
        assert row["hold_cap"] == pytest.approx(78.62)
        assert row["shares_ratio_pct"] == pytest.approx(20.95)
        assert row["avg_shares_ratio_pct"] == pytest.approx(1.10)

    def test_registered_structured(self):
        assert FEATURE_TABLE["national_hold"]["parse"] is _parse_national_hold

    def test_empty(self):
        result = _parse_national_hold("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "stocks"  # 缺省回退个股视图


# ── Phase 17.13: 沪深港通持股（东财 hsgtcg 域） ──

HSGT_HOLD_BOARD_MD = """# 北向持股板块排行 | 行业 | 2026-06-30
# Source: 东财 datacenter (沪深港通持股)

板块 | 持股只数 | 持股数(亿股) | 持股市值(亿元) | 增持市值(亿元) | 增持幅度(%) | 持股数变动(%) | 占板块比(%) | 重仓股 | 重仓股市值(亿元) | 板块总市值(亿元)
半导体 | 144 | 20.98 | 4524.76 | 2551.43 | 129.30 | 23.69 | 3.34 | 北方华创 | 834.50 | 135626.59
银行Ⅱ | 42 | 141.22 | 1432.66 | -200.01 | -12.25 | -5.45 | 1.01 | 招商银行 | 389.57 | 141688.21
"""

HSGT_HOLD_SOUTH_MD = """# 南向持股个股统计 | 港股通(沪) | 2026-09-30
# Source: 东财 datacenter (沪深港通持股)

代码 | 简称 | 收盘价(港元) | 涨跌幅(%) | 持股数(亿股) | 持股市值(亿港元) | 占总股本比(%) | 持股数变动(万股) | 增持市值(亿港元) | 增持幅度(%) | 行业
00700 | 腾讯控股 | 431.00 | -0.23 | 10.79 | 4652.44 | 11.86 | -221.12 | -9.48 | -0.20 | 软件服务
00939 | 建设银行 | 9.82 | 1.34 | 363.20 | 3566.58 | 15.10 | -1598.37 | -1.56 | -0.04 | 银行
"""

# ── Phase 17.14: 北向持股个股排行 / 北向机构持股排行（东财 hsgtcg 域） ──

HSGT_HOLD_NORTH_MD = """# 北向持股个股排行 | 沪股通 | 2026-06-30
# Source: 东财 datacenter (沪深港通持股)

代码 | 简称 | 收盘价(元) | 涨跌幅(%) | 持股数(亿股) | 机构家数 | 持股市值(亿元) | 占流通股比(%) | 占总股本比(%) | 所属板块
600519 | 贵州茅台 | 1185.49 | -0.79 | 0.54 | 90 | 636.75 | 4.30 | 4.30 | 白酒Ⅱ
688012 | 中微公司 | 468.50 | 2.59 | 1.26 | 29 | 590.53 | 13.38 | 13.23 | 半导体
"""

HSGT_HOLD_ORG_MD = """# 北向机构持股排行 | 北向合计 | 2026-06-30
# Source: 东财 datacenter (沪深港通持股)

机构名称 | 持股只数 | 持股数(亿股) | 持股市值(亿元) | 持股数变动(%) | 持股只数变动(%) | 增持幅度(%)
香港上海汇丰银行有限公司 | 3036 | 473.30 | 15044.47 | 5.64 | 3.94 | 22.74
渣打银行(香港)有限公司 | 2793 | 205.57 | 5540.70 | 11.61 | 2.35 | 22.32
"""


class TestHsgtHoldParse:
    """Phase 17.13/17.14 — 沪深港通持股 parser（四视图自标题反解）。"""

    def test_board_view(self):
        result = _parse_hsgt_hold(HSGT_HOLD_BOARD_MD, "000000", DATE, {})
        assert result["view"] == "board"
        assert result["scope"] == "行业"
        assert result["trade_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["board"] == "半导体"
        assert row["stock_count"] == pytest.approx(144)
        assert row["shares"] == pytest.approx(20.98)
        assert row["hold_cap"] == pytest.approx(4524.76)
        assert row["add_cap"] == pytest.approx(2551.43)
        assert row["add_amp_pct"] == pytest.approx(129.30)
        assert row["board_ratio_pct"] == pytest.approx(3.34)
        assert row["max_hold_stock"] == "北方华创"
        assert row["board_cap"] == pytest.approx(135626.59)
        assert result["items"][1]["add_cap"] == pytest.approx(-200.01)

    def test_south_view(self):
        result = _parse_hsgt_hold(HSGT_HOLD_SOUTH_MD, "000000", DATE, {})
        assert result["view"] == "south"
        assert result["scope"] == "港股通(沪)"
        assert result["trade_date"] == "2026-09-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "00700"
        assert row["name"] == "腾讯控股"
        assert row["close"] == pytest.approx(431.00)
        assert row["hold_cap"] == pytest.approx(4652.44)
        assert row["total_ratio_pct"] == pytest.approx(11.86)
        assert row["shares_change"] == pytest.approx(-221.12)
        assert row["add_cap"] == pytest.approx(-9.48)
        assert row["industry"] == "软件服务"

    def test_north_view(self):
        result = _parse_hsgt_hold(HSGT_HOLD_NORTH_MD, "000000", DATE, {})
        assert result["view"] == "north"
        assert result["scope"] == "沪股通"
        assert result["trade_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["close"] == pytest.approx(1185.49)
        assert row["change_pct"] == pytest.approx(-0.79)
        assert row["shares"] == pytest.approx(0.54)
        assert row["org_count"] == pytest.approx(90)
        assert row["hold_cap"] == pytest.approx(636.75)
        assert row["free_ratio_pct"] == pytest.approx(4.30)
        assert row["total_ratio_pct"] == pytest.approx(4.30)
        assert row["board"] == "白酒Ⅱ"
        assert result["items"][1]["hold_cap"] == pytest.approx(590.53)

    def test_org_view(self):
        result = _parse_hsgt_hold(HSGT_HOLD_ORG_MD, "000000", DATE, {})
        assert result["view"] == "org"
        assert result["scope"] == "北向合计"
        assert result["trade_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["org"] == "香港上海汇丰银行有限公司"
        assert row["stock_count"] == pytest.approx(3036)
        assert row["shares"] == pytest.approx(473.30)
        assert row["hold_cap"] == pytest.approx(15044.47)
        assert row["shares_chg_pct"] == pytest.approx(5.64)
        assert row["count_chg_pct"] == pytest.approx(3.94)
        assert row["add_amp_pct"] == pytest.approx(22.74)

    def test_registered_structured(self):
        assert FEATURE_TABLE["hsgt_hold"]["parse"] is _parse_hsgt_hold

    def test_empty(self):
        result = _parse_hsgt_hold("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "board"  # 缺省回退板块视图


# ── Phase 17.15: 机构持仓股（东财 zlsj 域 / RPT_MAIN_ORGHOLD） ──

INST_HOLD_RANK_MD = """# 机构持仓股 | 基金 | 2026-06-30
# Source: 东财 datacenter (机构持仓股)

代码 | 简称 | 持仓机构数(家) | 持股总数(万股) | 持股市值(亿元) | 占流通股比(%) | 占总股本比(%) | 持股变化 | 变动数量(万股) | 变动比例(%)
300308 | 中际旭创 | 3578 | 21473.26 | 2727.10 | 19.35 | 19.25 | 减仓 | -1587.77 | -6.89
300502 | 新易盛 | 2886 | 36086.66 | 2190.46 | 28.77 | 25.88 | 增仓 | 10212.99 | 39.47
"""


class TestInstHoldRankParse:
    """Phase 17.15 — 机构持仓股 parser（单视图，10 列自标题反解）。"""

    def test_view(self):
        result = _parse_inst_hold_rank(INST_HOLD_RANK_MD, "000000", DATE, {})
        assert result["view"] == "inst"
        assert result["scope"] == "基金"
        assert result["trade_date"] == "2026-06-30"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "300308"
        assert row["name"] == "中际旭创"
        assert row["org_count"] == pytest.approx(3578)
        assert row["shares"] == pytest.approx(21473.26)
        assert row["hold_value"] == pytest.approx(2727.10)
        assert row["free_ratio_pct"] == pytest.approx(19.35)
        assert row["total_ratio_pct"] == pytest.approx(19.25)
        assert row["hold_change"] == "减仓"
        assert row["change_shares"] == pytest.approx(-1587.77)
        assert row["change_ratio_pct"] == pytest.approx(-6.89)
        assert result["items"][1]["hold_change"] == "增仓"

    def test_registered_structured(self):
        assert FEATURE_TABLE["inst_hold_rank"]["parse"] is _parse_inst_hold_rank

    def test_empty(self):
        result = _parse_inst_hold_rank("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "inst"


SHARE_LIFT_DETAIL_MD = """# 限售解禁明细 | 2026-10-01~2026-10-31
# Source: 东财 datacenter (限售解禁)

代码 | 简称 | 解禁时间 | 限售股类型 | 解禁数量(万股) | 实际解禁数量(万股) | 实际解禁市值(万元) | 占解禁前流通市值比例(%) | 最新收盘价(元) | 解禁前20日涨跌幅(%) | 解禁后20日涨跌幅(%) | 占总股本比(%) | 批次股东数(家)
601868 | 中国能建 | 2026-10-08 | 定向增发机构配售股份 | 254901.96 | 254901.96 | 609215.69 | 7.86 | 2.39 | - | - | 5.76 | 8
601088 | 中国神华 | 2026-10-08 | 定向增发机构配售股份 | 45766.59 | 45766.59 | 2187643.02 | 2.78 | 47.80 | - | - | 2.11 | 13
"""

SHARE_LIFT_CALENDAR_MD = """# 解禁日历 | 全部股票 | day
# Source: 东财 datacenter (解禁日历)

时间 | 解禁股票家数(家) | 解禁数量(万股) | 实际解禁市值(万元) | 对照指数 | 指数涨跌幅(%)
2026-08-13 | 2 | 354.61 | 7841.83 | 4663.95 | -0.57
2026-08-14 | 2 | 53734.63 | 269261.96 | 4665.88 | 0.04
"""

SHARE_LIFT_SUMMARY_MD = """# 解禁统计 | 月
# Source: 东财 datacenter (解禁统计)

周期 | 解禁股票家数(家) | 解禁数量(万股) | 解禁市值(万元)
月 | 146 | 1264843.44 | 31348044.44
"""


class TestShareLiftParse:
    """Phase 17.16 — 限售解禁 parser（三视图：明细 / 日历 / 统计，标题反解）。"""

    def test_detail_view(self):
        result = _parse_share_lift(SHARE_LIFT_DETAIL_MD, "000000", DATE, {})
        assert result["view"] == "detail"
        assert result["scope"] == "2026-10-01~2026-10-31"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "601868"
        assert row["name"] == "中国能建"
        assert row["free_date"] == "2026-10-08"
        assert row["shares_type"] == "定向增发机构配售股份"
        assert row["current_shares"] == pytest.approx(254901.96)
        assert row["able_shares"] == pytest.approx(254901.96)
        assert row["lift_cap"] == pytest.approx(609215.69)
        assert row["free_ratio_pct"] == pytest.approx(7.86)
        assert row["close"] == pytest.approx(2.39)
        assert row["b20_pct"] is None
        assert row["a20_pct"] is None
        assert row["total_ratio_pct"] == pytest.approx(5.76)
        assert row["holder_num"] == pytest.approx(8)
        assert result["items"][1]["code"] == "601088"

    def test_calendar_view(self):
        result = _parse_share_lift(SHARE_LIFT_CALENDAR_MD, "000000", DATE, {})
        assert result["view"] == "calendar"
        assert result["scope"] == "全部股票"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["when"] == "2026-08-13"
        assert row["org_count"] == pytest.approx(2)
        assert row["lift_shares"] == pytest.approx(354.61)
        assert row["lift_cap"] == pytest.approx(7841.83)
        assert row["index_price"] == pytest.approx(4663.95)
        assert row["index_chg_pct"] == pytest.approx(-0.57)

    def test_summary_view(self):
        result = _parse_share_lift(SHARE_LIFT_SUMMARY_MD, "000000", DATE, {})
        assert result["view"] == "summary"
        assert result["scope"] == "月"
        assert result["total"] == 1
        row = result["items"][0]
        assert row["cycle"] == "月"
        assert row["org_count"] == pytest.approx(146)
        assert row["lift_shares"] == pytest.approx(1264843.44)
        assert row["lift_cap"] == pytest.approx(31348044.44)

    def test_registered_structured(self):
        assert FEATURE_TABLE["share_lift"]["parse"] is _parse_share_lift

    def test_empty(self):
        result = _parse_share_lift("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "detail"  # 缺省回退明细视图


HOLDER_NUM_RANK_MD = """# 股东户数排行 | 筹码集中
# Source: 东财 datacenter (股东户数)

代码 | 简称 | 股东户数(户) | 上期户数(户) | 户数增减(户) | 增减比例(%) | 区间涨跌幅(%) | 户均持股市值(万元) | 户均持股数量(万股) | 总市值(亿元) | 总股本(亿股) | 统计截止日 | 公告日期
600519 | 贵州茅台 | 296404 | 243159 | 53245 | 21.90 | -16.31 | 499.98 | 0.42 | 14819.59 | 12.50 | 2026-06-30 | 2026-08-26
000001 | 平安银行 | 450712 | 457610 | -6898 | -1.51 | -6.31 | 43.27 | 4.31 | 1950.29 | 194.06 | 2026-06-30 | 2026-08-15
"""


class TestHolderNumRankParse:
    """Phase 17.17 — 股东户数排行 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_holder_num_rank(HOLDER_NUM_RANK_MD, "000000", DATE, {})
        assert result["view"] == "rank"
        assert result["scope"] == "筹码集中"
        # 标题无日期 → trade_date 回退入参 date
        assert result["trade_date"] == DATE
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600519"
        assert row["name"] == "贵州茅台"
        assert row["holder_num"] == pytest.approx(296404)
        assert row["pre_holder_num"] == pytest.approx(243159)
        assert row["holder_change"] == pytest.approx(53245)
        assert row["chg_ratio_pct"] == pytest.approx(21.90)
        assert row["interval_pct"] == pytest.approx(-16.31)
        assert row["avg_market_cap"] == pytest.approx(499.98)
        assert row["avg_hold_num"] == pytest.approx(0.42)
        assert row["total_market_cap"] == pytest.approx(14819.59)
        assert row["total_shares"] == pytest.approx(12.50)
        assert row["end_date"] == "2026-06-30"
        assert row["notice_date"] == "2026-08-26"
        assert result["items"][1]["chg_ratio_pct"] == pytest.approx(-1.51)

    def test_registered_structured(self):
        assert FEATURE_TABLE["holder_num_rank"]["parse"] is _parse_holder_num_rank

    def test_empty(self):
        result = _parse_holder_num_rank("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "rank"


IPO_YIELD_MD = """# 打新收益率 | 收益率排行 | 2025-10-03~2026-10-03
# Source: 东财 datacenter (打新收益率)

代码 | 简称 | 发行价(元) | 最新价(元) | 网上中签率(%) | 网下中签率(%) | 总发行数量(万股) | 开盘溢价(%) | 首日涨幅(%) | 打新收益率(%) | 上市日期
688797 | 臻宝科技 | 44.56 | 241.60 | 0.0217 | 0.0197 | 3882.26 | 905.39 | 1212.84 | 1553.86 | 2026-06-24
688635 | 长进光子 | 40.98 | 251.50 | 0.0205 | 0.0191 | 2341.75 | 1193.31 | 1510.52 | 1536.41 | 2026-05-27
"""


class TestIpoYieldParse:
    """Phase 17.18 — 打新收益率 parser（单视图，11 列自标题反解）。"""

    def test_view(self):
        result = _parse_ipo_yield(IPO_YIELD_MD, "000000", DATE, {})
        assert result["view"] == "yield"
        assert result["scope"] == "收益率排行"
        assert result["trade_date"] == "2025-10-03"  # 标题内首个日期
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "688797"
        assert row["name"] == "臻宝科技"
        assert row["issue_price"] == pytest.approx(44.56)
        assert row["latest_price"] == pytest.approx(241.60)
        assert row["online_lwr_pct"] == pytest.approx(0.0217)
        assert row["offline_ratio_pct"] == pytest.approx(0.0197)
        assert row["issue_shares"] == pytest.approx(3882.26)
        assert row["open_premium_pct"] == pytest.approx(905.39)
        assert row["first_day_pct"] == pytest.approx(1212.84)
        assert row["ipo_yield_pct"] == pytest.approx(1553.86)
        assert row["listing_date"] == "2026-06-24"
        assert result["items"][1]["ipo_yield_pct"] == pytest.approx(1536.41)

    def test_registered_structured(self):
        assert FEATURE_TABLE["ipo_yield"]["parse"] is _parse_ipo_yield

    def test_empty(self):
        result = _parse_ipo_yield("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "yield"


MACRO_RRR_MD = """# 存款准备金率
# Source: 东方财富 datacenter (存款准备金率)

公布日期 | 生效日期 | 大型-调整前(%) | 大型-调整后(%) | 大型-调整幅度(%) | 中小-调整前(%) | 中小-调整后(%) | 中小-调整幅度(%)
2025-05-07 | 2025-05-15 | 9.50 | 9.00 | -0.50 | 6.50 | 6.00 | -0.50
2024-09-27 | 2024-09-27 | 10.00 | 9.50 | -0.50 | 7.00 | 6.50 | -0.50
"""

MACRO_CREDIT_MD = """# 新增人民币贷款
# Source: 东方财富 datacenter (新增人民币贷款)

月份 | 新增人民币贷款(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)
2026-08 | 552 | -91.17 | 109.36 | 102261 | -20.92
2026-07 | -5896 | -37.24 | -133.41 | 101709 | -17.35
"""


class TestMacroRrrParse:
    """Phase 17.19 — 存款准备金率 parser（单视图，8 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_rrr(MACRO_RRR_MD, "000000", DATE, {})
        assert result["view"] == "rrr"
        assert result["scope"] == "存款准备金率"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["publish_date"] == "2025-05-07"
        assert row["effective_date"] == "2025-05-15"
        assert row["large_before"] == pytest.approx(9.5)
        assert row["large_after"] == pytest.approx(9.0)
        assert row["large_change"] == pytest.approx(-0.5)
        assert row["small_before"] == pytest.approx(6.5)
        assert row["small_after"] == pytest.approx(6.0)
        assert row["small_change"] == pytest.approx(-0.5)
        assert result["items"][1]["large_after"] == pytest.approx(9.5)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_rrr"]["parse"] is _parse_macro_rrr

    def test_empty(self):
        result = _parse_macro_rrr("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "rrr"


class TestMacroCreditParse:
    """Phase 17.19 — 新增人民币贷款 parser（单视图，6 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_credit(MACRO_CREDIT_MD, "000000", DATE, {})
        assert result["view"] == "credit"
        assert result["scope"] == "新增人民币贷款"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["loan"] == pytest.approx(552)
        assert row["yoy_pct"] == pytest.approx(-91.17)
        assert row["mom_pct"] == pytest.approx(109.36)
        assert row["accumulate"] == pytest.approx(102261)
        assert row["accumulate_yoy_pct"] == pytest.approx(-20.92)
        assert result["items"][1]["loan"] == pytest.approx(-5896)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_credit"]["parse"] is _parse_macro_credit

    def test_empty(self):
        result = _parse_macro_credit("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "credit"


MACRO_SUPPLY_MD = """# 货币供应量
# Source: 东方财富 datacenter (货币供应量)

月份 | M2(亿元) | M2同比(%) | M2环比(%) | M1(亿元) | M1同比(%) | M1环比(%) | M0(亿元) | M0同比(%) | M0环比(%)
2026-08 | 3568083.60 | 7.50 | 0.37 | 1157741.43 | 4.10 | 0.27 | 148311.98 | 11.20 | 0.07
2026-07 | 3555077.24 | 7.70 | -0.34 | 1154623.00 | 4.00 | -2.54 | 148202.86 | 11.60 | 0.57
"""


class TestMacroSupplyParse:
    """Phase 17.21 — 货币供应量 M2/M1/M0 parser（单视图，10 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_supply(MACRO_SUPPLY_MD, "000000", DATE, {})
        assert result["view"] == "supply"
        assert result["scope"] == "货币供应量"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["m2"] == pytest.approx(3568083.60)
        assert row["m2_yoy_pct"] == pytest.approx(7.50)
        assert row["m2_mom_pct"] == pytest.approx(0.37)
        assert row["m1"] == pytest.approx(1157741.43)
        assert row["m1_yoy_pct"] == pytest.approx(4.10)
        assert row["m1_mom_pct"] == pytest.approx(0.27)
        assert row["m0"] == pytest.approx(148311.98)
        assert row["m0_yoy_pct"] == pytest.approx(11.20)
        assert row["m0_mom_pct"] == pytest.approx(0.07)
        assert result["items"][1]["m1_mom_pct"] == pytest.approx(-2.54)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_supply"]["parse"] is _parse_macro_supply

    def test_empty(self):
        result = _parse_macro_supply("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "supply"


MACRO_RETAIL_MD = """# 社会消费品零售总额
# Source: 东方财富 datacenter (社会消费品零售总额)

月份 | 当月(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)
2026-08 | 39824.40 | 0.40 | 2.06 | 327568.80 | 1.10
2026-07 | 39022.30 | 0.60 | -8.59 | 287744.40 | 1.20
"""

MACRO_INDUSTRIAL_MD = """# 工业增加值增长
# Source: 东方财富 datacenter (工业增加值增长)

月份 | 同比增长(%) | 累计增长(%)
2026-08 | 5.2 | 5.3
2026-07 | 4.5 | 5.3
"""

MACRO_INVESTMENT_MD = """# 城镇固定资产投资
# Source: 东方财富 datacenter (城镇固定资产投资)

月份 | 当月(亿元) | 同比(%) | 环比(%) | 自年初累计(亿元)
2026-08 | 32764.00 | -13.51 | -3.52 | 293092.00
2026-07 | 33958.00 | -14.19 | -29.04 | 260328.00
"""


class TestMacroRetailParse:
    """Phase 17.22 — 社会消费品零售总额 parser（单视图，6 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_retail(MACRO_RETAIL_MD, "000000", DATE, {})
        assert result["view"] == "retail"
        assert result["scope"] == "社会消费品零售总额"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["retail"] == pytest.approx(39824.40)
        assert row["retail_yoy_pct"] == pytest.approx(0.40)
        assert row["retail_mom_pct"] == pytest.approx(2.06)
        assert row["retail_accumulate"] == pytest.approx(327568.80)
        assert row["retail_accumulate_yoy_pct"] == pytest.approx(1.10)
        assert result["items"][1]["retail_mom_pct"] == pytest.approx(-8.59)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_retail"]["parse"] is _parse_macro_retail

    def test_empty(self):
        result = _parse_macro_retail("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "retail"


class TestMacroIndustrialParse:
    """Phase 17.22 — 工业增加值增长 parser（单视图，3 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_industrial(MACRO_INDUSTRIAL_MD, "000000", DATE, {})
        assert result["view"] == "industrial"
        assert result["scope"] == "工业增加值增长"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["yoy_pct"] == pytest.approx(5.2)
        assert row["accumulate_pct"] == pytest.approx(5.3)
        assert result["items"][1]["yoy_pct"] == pytest.approx(4.5)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_industrial"]["parse"] is _parse_macro_industrial

    def test_empty(self):
        result = _parse_macro_industrial("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "industrial"


class TestMacroInvestmentParse:
    """Phase 17.22 — 城镇固定资产投资 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_investment(MACRO_INVESTMENT_MD, "000000", DATE, {})
        assert result["view"] == "investment"
        assert result["scope"] == "城镇固定资产投资"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["invest"] == pytest.approx(32764.00)
        assert row["invest_yoy_pct"] == pytest.approx(-13.51)
        assert row["invest_mom_pct"] == pytest.approx(-3.52)
        assert row["invest_accumulate"] == pytest.approx(293092.00)
        assert result["items"][1]["invest_accumulate"] == pytest.approx(260328.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_investment"]["parse"] is _parse_macro_investment

    def test_empty(self):
        result = _parse_macro_investment("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "investment"


MACRO_CUSTOMS_MD = """# 海关进出口
# Source: 东方财富 datacenter (海关进出口)

月份 | 出口当月(亿美元) | 出口同比(%) | 出口环比(%) | 进口当月(亿美元) | 进口同比(%) | 进口环比(%) | 出口累计(亿美元) | 出口累计同比(%) | 进口累计(亿美元) | 进口累计同比(%)
2026-08 | 4014.41 | 25.00 | 0.91 | 2823.56 | 28.20 | -1.04 | 29238.39 | 19.30 | 21183.33 | 27.00
2026-07 | 3978.33 | 23.90 | -3.40 | 2853.33 | 27.50 | -0.36 | 25223.98 | 18.50 | 18359.77 | 26.80
"""

MACRO_RESERVES_MD = """# 外汇和黄金储备
# Source: 东方财富 datacenter (外汇和黄金储备)

月份 | 外汇储备(亿美元) | 外汇储备同比(%) | 外汇储备环比(%) | 黄金储备(亿美元) | 黄金储备同比(%) | 黄金储备环比(%)
2026-08 | 34383.25 | 3.50 | 0.57 | 3500.80 | 37.91 | 14.27
2026-07 | 34187.76 | 3.84 | 0.07 | 3063.54 | 25.56 | 0.87
"""


class TestMacroCustomsParse:
    """Phase 17.23 — 海关进出口 parser（单视图，11 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_customs(MACRO_CUSTOMS_MD, "000000", DATE, {})
        assert result["view"] == "customs"
        assert result["scope"] == "海关进出口"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["export"] == pytest.approx(4014.41)
        assert row["export_yoy_pct"] == pytest.approx(25.00)
        assert row["export_mom_pct"] == pytest.approx(0.91)
        assert row["import"] == pytest.approx(2823.56)
        assert row["import_yoy_pct"] == pytest.approx(28.20)
        assert row["import_mom_pct"] == pytest.approx(-1.04)
        assert row["export_accumulate"] == pytest.approx(29238.39)
        assert row["export_accumulate_yoy_pct"] == pytest.approx(19.30)
        assert row["import_accumulate"] == pytest.approx(21183.33)
        assert row["import_accumulate_yoy_pct"] == pytest.approx(27.00)
        assert result["items"][1]["import"] == pytest.approx(2853.33)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_customs"]["parse"] is _parse_macro_customs

    def test_empty(self):
        result = _parse_macro_customs("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "customs"


class TestMacroReservesParse:
    """Phase 17.23 — 外汇和黄金储备 parser（单视图，7 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_reserves(MACRO_RESERVES_MD, "000000", DATE, {})
        assert result["view"] == "reserves"
        assert result["scope"] == "外汇和黄金储备"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["forex"] == pytest.approx(34383.25)
        assert row["forex_yoy_pct"] == pytest.approx(3.50)
        assert row["forex_mom_pct"] == pytest.approx(0.57)
        assert row["gold"] == pytest.approx(3500.80)
        assert row["gold_yoy_pct"] == pytest.approx(37.91)
        assert row["gold_mom_pct"] == pytest.approx(14.27)
        assert result["items"][1]["gold"] == pytest.approx(3063.54)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_reserves"]["parse"] is _parse_macro_reserves

    def test_empty(self):
        result = _parse_macro_reserves("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "reserves"


MACRO_FISCAL_INCOME_MD = """# 财政收入
# Source: 东方财富 datacenter (财政收入)

月份 | 当月(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)
2026-08 | 12937.00 | 4.68 | -42.88 | 156633.00 | 5.70
2026-07 | 22649.00 | 11.72 | 10.04 | 143696.00 | 5.80
"""

MACRO_TAX_MD = """# 全国税收收入
# Source: 东方财富 datacenter (全国税收收入)

季度 | 税收收入合计(亿元) | 较上年同期(%) | 季度环比(%)
2026-Q2 | 97865.00 | 5.30 | 1.76
2026-Q1 | 48505.00 | 2.20 | 11.00
"""


class TestMacroFiscalIncomeParse:
    """Phase 17.24 — 财政收入 parser（单视图，6 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_fiscal_income(MACRO_FISCAL_INCOME_MD, "000000", DATE, {})
        assert result["view"] == "fiscal_income"
        assert result["scope"] == "财政收入"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["income"] == pytest.approx(12937.00)
        assert row["income_yoy_pct"] == pytest.approx(4.68)
        assert row["income_mom_pct"] == pytest.approx(-42.88)
        assert row["income_accumulate"] == pytest.approx(156633.00)
        assert row["income_accumulate_yoy_pct"] == pytest.approx(5.70)
        assert result["items"][1]["income"] == pytest.approx(22649.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_fiscal_income"]["parse"] is _parse_macro_fiscal_income

    def test_empty(self):
        result = _parse_macro_fiscal_income("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "fiscal_income"


class TestMacroTaxParse:
    """Phase 17.24 — 全国税收收入 parser（单视图，4 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_tax(MACRO_TAX_MD, "000000", DATE, {})
        assert result["view"] == "tax"
        assert result["scope"] == "全国税收收入"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["quarter"] == "2026-Q2"
        assert row["tax_income"] == pytest.approx(97865.00)
        assert row["tax_income_yoy_pct"] == pytest.approx(5.30)
        assert row["tax_income_mom_pct"] == pytest.approx(1.76)
        assert result["items"][1]["tax_income"] == pytest.approx(48505.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_tax"]["parse"] is _parse_macro_tax

    def test_empty(self):
        result = _parse_macro_tax("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "tax"


MACRO_BOOM_INDEX_MD = """# 企业景气指数
# Source: 东方财富 datacenter (企业景气指数)

季度 | 企业景气指数 | 同比(%) | 环比(%)
2026-Q2 | 109.50 | 9.50 | 0.20
2026-Q1 | 109.30 | 9.30 | 0.90
"""

MACRO_CONSUMER_CONFIDENCE_MD = """# 消费者信心指数
# Source: 东方财富 datacenter (消费者信心指数)

月份 | 消费者信心指数 | 同比(%) | 环比(%) | 消费者满意指数 | 同比(%) | 环比(%) | 消费者预期指数 | 同比(%) | 环比(%)
2026-08 | 89.50 | 0.34 | 0.34 | 88.40 | 0.68 | 0.91 | 90.30 | 0.22 | 0.00
2026-07 | 89.20 | 0.22 | -0.22 | 87.60 | -0.11 | -0.23 | 90.30 | 0.44 | -0.11
"""

MACRO_GOODS_INDEX_MD = """# 企业商品价格指数
# Source: 东方财富 datacenter (企业商品价格指数)

月份 | 总指数 | 同比(%) | 环比(%) | 农产品 | 同比(%) | 环比(%) | 矿产品 | 同比(%) | 环比(%) | 能源 | 同比(%) | 环比(%)
2026-08 | 102.70 | 5.55 | 0.49 | 96.00 | 4.80 | 0.63 | 109.00 | 2.73 | -1.27 | 105.70 | 12.45 | 2.72
2026-07 | 102.20 | 5.25 | -0.78 | 95.40 | -1.34 | 1.17 | 110.40 | 7.50 | -2.21 | 102.90 | 10.76 | -4.90
"""


class TestMacroBoomIndexParse:
    """Phase 17.25 — 企业景气指数 parser（单视图，4 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_boom_index(MACRO_BOOM_INDEX_MD, "000000", DATE, {})
        assert result["view"] == "boom_index"
        assert result["scope"] == "企业景气指数"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["quarter"] == "2026-Q2"
        assert row["boom_index"] == pytest.approx(109.50)
        assert row["boom_yoy_pct"] == pytest.approx(9.50)
        assert row["boom_mom_pct"] == pytest.approx(0.20)
        assert result["items"][1]["boom_index"] == pytest.approx(109.30)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_boom_index"]["parse"] is _parse_macro_boom_index

    def test_empty(self):
        result = _parse_macro_boom_index("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "boom_index"


class TestMacroConsumerConfidenceParse:
    """Phase 17.25 — 消费者信心指数 parser（单视图，10 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_consumer_confidence(
            MACRO_CONSUMER_CONFIDENCE_MD, "000000", DATE, {}
        )
        assert result["view"] == "consumer_confidence"
        assert result["scope"] == "消费者信心指数"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["faith_index"] == pytest.approx(89.50)
        assert row["faith_yoy_pct"] == pytest.approx(0.34)
        assert row["faith_mom_pct"] == pytest.approx(0.34)
        assert row["astis_index"] == pytest.approx(88.40)
        assert row["astis_yoy_pct"] == pytest.approx(0.68)
        assert row["astis_mom_pct"] == pytest.approx(0.91)
        assert row["expect_index"] == pytest.approx(90.30)
        assert row["expect_yoy_pct"] == pytest.approx(0.22)
        assert row["expect_mom_pct"] == pytest.approx(0.00)
        assert result["items"][1]["faith_index"] == pytest.approx(89.20)

    def test_registered_structured(self):
        assert (
            FEATURE_TABLE["macro_consumer_confidence"]["parse"]
            is _parse_macro_consumer_confidence
        )

    def test_empty(self):
        result = _parse_macro_consumer_confidence("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "consumer_confidence"


class TestMacroGoodsIndexParse:
    """Phase 17.25 — 企业商品价格指数 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_goods_index(MACRO_GOODS_INDEX_MD, "000000", DATE, {})
        assert result["view"] == "goods_index"
        assert result["scope"] == "企业商品价格指数"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["goods_index"] == pytest.approx(102.70)
        assert row["goods_yoy_pct"] == pytest.approx(5.55)
        assert row["goods_mom_pct"] == pytest.approx(0.49)
        assert row["farm_index"] == pytest.approx(96.00)
        assert row["farm_yoy_pct"] == pytest.approx(4.80)
        assert row["farm_mom_pct"] == pytest.approx(0.63)
        assert row["mineral_index"] == pytest.approx(109.00)
        assert row["mineral_yoy_pct"] == pytest.approx(2.73)
        assert row["mineral_mom_pct"] == pytest.approx(-1.27)
        assert row["energy_index"] == pytest.approx(105.70)
        assert row["energy_yoy_pct"] == pytest.approx(12.45)
        assert row["energy_mom_pct"] == pytest.approx(2.72)
        assert result["items"][1]["goods_index"] == pytest.approx(102.20)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_goods_index"]["parse"] is _parse_macro_goods_index

    def test_empty(self):
        result = _parse_macro_goods_index("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "goods_index"


MACRO_FOREX_DEPOSIT_MD = """# 本外币存款
# Source: 东方财富 datacenter (本外币存款)

月份 | 当月新增(亿元) | 同比(%) | 环比(%) | 存款余额(亿元)
2026-08 | 12800.14 | -39.82 | 687.83 | 3557702.70
2026-07 | 1624.74 | -55.89 | -91.64 | 3544902.56
"""

MACRO_FOREX_LOAN_MD = """# 外汇贷款
# Source: 东方财富 datacenter (外汇贷款)

月份 | 当月新增(亿美元) | 同比(%) | 环比(%) | 贷款余额(亿美元)
2026-08 | 33.00 | 180.49 | 512.50 | 5602.00
2026-07 | -8.00 | 84.31 | -117.78 | 5569.00
"""

MACRO_FDI_MD = """# 外商直接投资
# Source: 东方财富 datacenter (外商直接投资)

年份 | 当年实际使用(亿美元) | 同比(%)
2025 | 1046.60 | -9.96
2024 | 1162.38 | -28.80
"""


class TestMacroForexDepositParse:
    """Phase 17.26 — 本外币存款 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_forex_deposit(MACRO_FOREX_DEPOSIT_MD, "000000", DATE, {})
        assert result["view"] == "forex_deposit"
        assert result["scope"] == "本外币存款"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["deposit"] == pytest.approx(12800.14)
        assert row["deposit_yoy_pct"] == pytest.approx(-39.82)
        assert row["deposit_mom_pct"] == pytest.approx(687.83)
        assert row["deposit_balance"] == pytest.approx(3557702.70)
        assert result["items"][1]["deposit"] == pytest.approx(1624.74)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_forex_deposit"]["parse"] is _parse_macro_forex_deposit

    def test_empty(self):
        result = _parse_macro_forex_deposit("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "forex_deposit"


class TestMacroForexLoanParse:
    """Phase 17.26 — 外汇贷款 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_forex_loan(MACRO_FOREX_LOAN_MD, "000000", DATE, {})
        assert result["view"] == "forex_loan"
        assert result["scope"] == "外汇贷款"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["loan"] == pytest.approx(33.00)
        assert row["loan_yoy_pct"] == pytest.approx(180.49)
        assert row["loan_mom_pct"] == pytest.approx(512.50)
        assert row["loan_balance"] == pytest.approx(5602.00)
        assert result["items"][1]["loan"] == pytest.approx(-8.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_forex_loan"]["parse"] is _parse_macro_forex_loan

    def test_empty(self):
        result = _parse_macro_forex_loan("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "forex_loan"


class TestMacroFdiParse:
    """Phase 17.26 — 外商直接投资 parser（单视图，3 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_fdi(MACRO_FDI_MD, "000000", DATE, {})
        assert result["view"] == "fdi"
        assert result["scope"] == "外商直接投资"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["year"] == "2025"
        assert row["actual_foreign"] == pytest.approx(1046.60)
        assert row["actual_foreign_yoy_pct"] == pytest.approx(-9.96)
        assert result["items"][1]["actual_foreign"] == pytest.approx(1162.38)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_fdi"]["parse"] is _parse_macro_fdi

    def test_empty(self):
        result = _parse_macro_fdi("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "fdi"


MACRO_HOUSE_PRICE_MD = """# 70城住宅销售价格指数
# Source: 东方财富 datacenter (70城住宅销售价格指数)

月份 | 城市 | 新房同比指数 | 新房环比指数 | 二手房同比指数 | 二手房环比指数
2026-08 | 北京 | 97.70 | 99.80 | 96.50 | 99.90
2026-08 | 上海 | 103.00 | 100.40 | 99.20 | 100.30
"""


class TestMacroHousePriceParse:
    """Phase 17.27 — 70 城房价指数 parser（单视图，6 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_house_price(MACRO_HOUSE_PRICE_MD, "000000", DATE, {})
        assert result["view"] == "house_price"
        assert result["scope"] == "70城住宅销售价格指数"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-08"
        assert row["city"] == "北京"
        assert row["new_house_yoy_index"] == pytest.approx(97.70)
        assert row["new_house_mom_index"] == pytest.approx(99.80)
        assert row["second_house_yoy_index"] == pytest.approx(96.50)
        assert row["second_house_mom_index"] == pytest.approx(99.90)
        assert result["items"][1]["new_house_yoy_index"] == pytest.approx(103.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_house_price"]["parse"] is _parse_macro_house_price

    def test_empty(self):
        result = _parse_macro_house_price("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "house_price"


MACRO_LPR_MD = """# LPR报价与贷款基准利率
# Source: 东方财富 datacenter (LPR报价)

日期 | LPR_1Y(%) | LPR_5Y(%) | 贷款基准:1年内(%) | 贷款基准:5年以上(%)
2026-09-20 | 3.00 | 3.50 | 4.35 | 4.90
2019-08-20 | 4.25 | 4.85 | 4.35 | 4.90
"""

MACRO_TREASURY_YIELD_MD = """# 中美国债收益率
# Source: 东方财富 datacenter (中美国债收益率)

日期 | 中债2年(%) | 中债5年(%) | 中债10年(%) | 中债30年(%) | 中债10Y-2Y(%) | 美债2年(%) | 美债5年(%) | 美债10年(%) | 美债30年(%) | 美债10Y-2Y(%)
2026-09-30 | 1.27 | 1.41 | 1.68 | 2.10 | 0.42 | 4.88 | 5.09 | 5.29 | 5.64 | 0.41
2026-10-02 | - | - | - | - | - | 4.83 | 5.06 | 5.28 | 5.63 | 0.45
"""


class TestMacroLprParse:
    """Phase 17.28 — LPR 报价 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_lpr(MACRO_LPR_MD, "000000", DATE, {})
        assert result["view"] == "lpr"
        assert result["scope"] == "LPR报价与贷款基准利率"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-09-20"
        assert row["lpr_1y"] == pytest.approx(3.00)
        assert row["lpr_5y"] == pytest.approx(3.50)
        assert row["base_rate_1y"] == pytest.approx(4.35)
        assert row["base_rate_5y"] == pytest.approx(4.90)
        assert result["items"][1]["lpr_1y"] == pytest.approx(4.25)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_lpr"]["parse"] is _parse_macro_lpr

    def test_empty(self):
        result = _parse_macro_lpr("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lpr"


class TestMacroTreasuryYieldParse:
    """Phase 17.28 — 中美国债收益率 parser（单视图，11 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_treasury_yield(MACRO_TREASURY_YIELD_MD, "000000", DATE, {})
        assert result["view"] == "treasury_yield"
        assert result["scope"] == "中美国债收益率"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-09-30"
        assert row["cn_2y"] == pytest.approx(1.27)
        assert row["cn_10y"] == pytest.approx(1.68)
        assert row["cn_30y"] == pytest.approx(2.10)
        assert row["cn_10y_2y"] == pytest.approx(0.42)
        assert row["us_2y"] == pytest.approx(4.88)
        assert row["us_10y"] == pytest.approx(5.29)
        assert row["us_30y"] == pytest.approx(5.64)
        assert row["us_10y_2y"] == pytest.approx(0.41)
        # 休市日中国列 None，美国列有值
        holiday = result["items"][1]
        assert holiday["cn_2y"] is None
        assert holiday["us_10y"] == pytest.approx(5.28)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_treasury_yield"]["parse"] is _parse_macro_treasury_yield

    def test_empty(self):
        result = _parse_macro_treasury_yield("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "treasury_yield"


STOCK_FUND_FLOW_HIST_MD = """# 个股资金流历史 | 600519
# Source: 东财 push2his (个股资金流历史)

日期 | 收盘价(元) | 涨跌幅(%) | 主力净流入(亿元) | 主力净占比(%) | 超大单净流入(亿元) | 超大单净占比(%) | 大单净流入(亿元) | 大单净占比(%) | 中单净流入(亿元) | 中单净占比(%) | 小单净流入(亿元) | 小单净占比(%)
2026-09-29 | 1235.58 | -0.67 | 3.24 | 9.94 | 3.09 | 9.49 | 0.15 | 0.46 | -3.24 | -9.93 | -0.01 | -0.01
2026-09-30 | 1258.62 | 1.86 | 5.34 | 11.12 | 4.12 | 8.59 | 1.21 | 2.53 | -5.33 | -11.11 | -0.01 | -0.01
"""

MARKET_FUND_FLOW_HIST_MD = """# 大盘资金流历史
# Source: 东财 push2his (大盘资金流历史)

日期 | 上证主力净流入(亿元) | 上证主力净占比(%) | 上证收盘 | 上证涨跌幅(%) | 深证主力净流入(亿元) | 深证主力净占比(%) | 深证收盘 | 深证涨跌幅(%)
2026-09-29 | 0.03 | 0.00 | 3830.45 | 0.18 | 65.22 | 0.87 | 12901.95 | 0.34
2026-09-30 | -59.27 | -0.87 | 3842.19 | 0.31 | -77.02 | -1.02 | 12887.62 | -0.11
"""


class TestStockFundFlowHistParse:
    """Phase 17.29 — 个股资金流历史 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_stock_fund_flow_hist(STOCK_FUND_FLOW_HIST_MD, "600519", DATE, {})
        assert result["view"] == "stock_fund_flow_hist"
        assert result["scope"] == "个股资金流历史"
        assert result["total"] == 2
        row = result["items"][1]
        assert row["date"] == "2026-09-30"
        assert row["close"] == pytest.approx(1258.62)
        assert row["change_pct"] == pytest.approx(1.86)
        assert row["main_net_yi"] == pytest.approx(5.34)
        assert row["main_pct"] == pytest.approx(11.12)
        assert row["super_net_yi"] == pytest.approx(4.12)
        assert row["super_pct"] == pytest.approx(8.59)
        assert row["big_net_yi"] == pytest.approx(1.21)
        assert row["big_pct"] == pytest.approx(2.53)
        assert row["mid_net_yi"] == pytest.approx(-5.33)
        assert row["mid_pct"] == pytest.approx(-11.11)
        assert row["small_net_yi"] == pytest.approx(-0.01)
        assert row["small_pct"] == pytest.approx(-0.01)
        # 恒等式：主力 = 大单 + 超大单
        assert row["main_net_yi"] == pytest.approx(
            row["big_net_yi"] + row["super_net_yi"], abs=0.01
        )

    def test_registered_structured(self):
        assert FEATURE_TABLE["stock_fund_flow_hist"]["parse"] is _parse_stock_fund_flow_hist

    def test_empty(self):
        result = _parse_stock_fund_flow_hist("", "600519", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "stock_fund_flow_hist"


class TestMarketFundFlowHistParse:
    """Phase 17.29 — 大盘资金流历史 parser（单视图，9 列自标题反解）。"""

    def test_view(self):
        result = _parse_market_fund_flow_hist(MARKET_FUND_FLOW_HIST_MD, "000000", DATE, {})
        assert result["view"] == "market_fund_flow_hist"
        assert result["scope"] == "大盘资金流历史"
        assert result["total"] == 2
        row = result["items"][1]
        assert row["date"] == "2026-09-30"
        assert row["sh_main_net_yi"] == pytest.approx(-59.27)
        assert row["sh_main_pct"] == pytest.approx(-0.87)
        assert row["sh_close"] == pytest.approx(3842.19)
        assert row["sh_change_pct"] == pytest.approx(0.31)
        assert row["sz_main_net_yi"] == pytest.approx(-77.02)
        assert row["sz_main_pct"] == pytest.approx(-1.02)
        assert row["sz_close"] == pytest.approx(12887.62)
        assert row["sz_change_pct"] == pytest.approx(-0.11)

    def test_registered_structured(self):
        assert FEATURE_TABLE["market_fund_flow_hist"]["parse"] is _parse_market_fund_flow_hist

    def test_empty(self):
        result = _parse_market_fund_flow_hist("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "market_fund_flow_hist"


# ── Phase 17.40: 板块资金流历史 ─────────────────────────────────────────────────

BOARD_FUND_FLOW_HIST_MD = """# 板块资金流历史 | 半导体 | BK1036
# Source: 东财 push2his (板块资金流历史)

日期 | 板块指数收盘 | 涨跌幅(%) | 主力净流入(亿) | 主力净占比(%) | 超大单净流入(亿) | 超大单净占比(%) | 大单净流入(亿) | 大单净占比(%) | 中单净流入(亿) | 中单净占比(%) | 小单净流入(亿) | 小单净占比(%)
2026-11-12 | 2254.71 | -0.84 | 23.53 | 0.80 | 6.58 | 0.22 | 16.94 | 0.57 | -36.04 | -1.22 | 12.51 | 0.42
2026-11-13 | 2179.60 | -3.33 | -75.28 | -3.25 | -53.58 | -2.31 | -21.69 | -0.94 | 15.13 | 0.65 | 60.15 | 2.59
"""


class TestBoardFundFlowHistParse:
    """Phase 17.40 — 板块资金流历史 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_board_fund_flow_hist(BOARD_FUND_FLOW_HIST_MD, "000000", DATE, {})
        assert result["view"] == "board_fund_flow_hist"
        assert result["scope"] == "板块资金流历史"
        assert result["board"] == "半导体"
        assert result["code"] == "BK1036"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-11-12"
        assert row["index_close"] == pytest.approx(2254.71)
        assert row["chg_pct"] == pytest.approx(-0.84)
        assert row["main_yi"] == pytest.approx(23.53)
        assert row["main_pct"] == pytest.approx(0.80)
        assert row["super_yi"] == pytest.approx(6.58)
        assert row["big_yi"] == pytest.approx(16.94)
        assert row["mid_yi"] == pytest.approx(-36.04)
        assert row["small_yi"] == pytest.approx(12.51)

    def test_identity(self):
        """恒等式：主力 = 超大单 + 大单；主力 + 中单 + 小单 ≈ 0。"""
        result = _parse_board_fund_flow_hist(BOARD_FUND_FLOW_HIST_MD, "000000", DATE, {})
        row = result["items"][0]
        assert row["main_yi"] == pytest.approx(row["super_yi"] + row["big_yi"], abs=0.01)
        assert row["main_yi"] + row["mid_yi"] + row["small_yi"] == pytest.approx(0.0, abs=0.01)

    def test_registered_structured(self):
        assert FEATURE_TABLE["board_fund_flow_hist"]["parse"] is _parse_board_fund_flow_hist

    def test_empty(self):
        result = _parse_board_fund_flow_hist("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "board_fund_flow_hist"


OIL_PRICE_MD = """# 全国各省成品油零售价
# Source: 东财 datacenter (全国各省成品油零售价)

调价日 | 省份 | 89#汽油(元/升) | 涨跌(元/升) | 92#汽油(元/升) | 涨跌(元/升) | 95#汽油(元/升) | 涨跌(元/升) | 0#柴油(元/升) | 涨跌(元/升)
2026-09-25 | 安徽 | 8.02 | 0.29 | 8.55 | 0.31 | 9.14 | 0.33 | 8.34 | 0.33
2026-09-25 | 北京 | 8.06 | 0.30 | 8.61 | 0.32 | 9.17 | 0.34 | 8.36 | 0.34
"""

OIL_ADJUST_MD = """# 成品油调价历史
# Source: 东财 datacenter (成品油调价历史)

调价日期 | 汽油(元/吨) | 汽油涨跌(元/吨) | 柴油(元/吨) | 柴油涨跌(元/吨)
2026-09-12 | 9565.00 | 260.00 | 8505.00 | 250.00
2026-09-25 | 9960.00 | 395.00 | 8890.00 | 385.00
"""


class TestMacroOilPriceParse:
    """Phase 17.30 — 全国各省成品油零售价 parser（单视图，10 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_oil_price(OIL_PRICE_MD, "000000", DATE, {})
        assert result["view"] == "oil_price"
        assert result["scope"] == "全国各省成品油零售价"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-09-25"
        assert row["city"] == "安徽"
        assert row["gas89"] == pytest.approx(8.02)
        assert row["gas89_chg"] == pytest.approx(0.29)
        assert row["gas92"] == pytest.approx(8.55)
        assert row["gas92_chg"] == pytest.approx(0.31)
        assert row["gas95"] == pytest.approx(9.14)
        assert row["gas95_chg"] == pytest.approx(0.33)
        assert row["diesel0"] == pytest.approx(8.34)
        assert row["diesel0_chg"] == pytest.approx(0.33)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_oil_price"]["parse"] is _parse_macro_oil_price

    def test_empty(self):
        result = _parse_macro_oil_price("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "oil_price"


class TestMacroOilAdjustParse:
    """Phase 17.30 — 成品油调价历史 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_oil_adjust(OIL_ADJUST_MD, "000000", DATE, {})
        assert result["view"] == "oil_adjust"
        assert result["scope"] == "成品油调价历史"
        assert result["total"] == 2
        row = result["items"][1]
        assert row["date"] == "2026-09-25"
        assert row["gasoline"] == pytest.approx(9960.0)
        assert row["gasoline_chg"] == pytest.approx(395.0)
        assert row["diesel"] == pytest.approx(8890.0)
        assert row["diesel_chg"] == pytest.approx(385.0)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_oil_adjust"]["parse"] is _parse_macro_oil_adjust

    def test_empty(self):
        result = _parse_macro_oil_adjust("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "oil_adjust"


LHB_ORG_DAILY_MD = """# 机构买卖每日统计
# Source: 东财 datacenter (机构买卖每日统计)

上榜日期 | 代码 | 简称 | 收盘价(元) | 涨跌幅(%) | 买方机构数 | 卖方机构数 | 机构买入总额(万元) | 机构卖出总额(万元) | 机构买入净额(万元) | 市场总成交额(万元) | 净买额占比(%) | 换手率(%) | 流通市值(亿) | 上榜原因
2026-09-30 | 000002 | 万科A | 4.26 | 4.41 | 2 | 0 | 17877.05 | 6059.86 | 11817.19 | 515805.24 | 2.29 | 13.48 | 413.86 | 日振幅值达到15%的前5只证券
2026-09-30 | 000504 | 南华生物 | 12.42 | 10.01 | 2 | 3 | 6757.61 | 7386.08 | -628.47 | 86044.43 | -0.73 | 22.51 | 40.88 | 日涨幅偏离值达到7%的前5只证券
"""

LHB_ORG_SEAT_MD = """# 机构席位追踪
# Source: 东财 datacenter (机构席位追踪)

统计周期 | 代码 | 简称 | 所属板块 | 收盘价(元) | 涨跌幅(%) | 成交金额(万元) | 上榜次数 | 买入额(万元) | 买入次数 | 卖出额(万元) | 卖出次数 | 净买额(万元) | 近1月(%) | 近3月(%) | 近6月(%) | 近1年(%)
近一年 | 920088 | 科力股份 | 油服工程 | 46.20 | 0.87 | 761087.10 | 64 | 72756.57 | 71 | 72439.84 | 71 | 316.72 | -16.00 | 5.43 | 6.96 | 14.78
"""

LHB_STOCK_STAT_MD = """# 个股上榜统计
# Source: 东财 datacenter (个股上榜统计)

统计周期 | 代码 | 简称 | 最近上榜日 | 收盘价(元) | 涨跌幅(%) | 上榜次数 | 龙虎榜买入额(万元) | 龙虎榜卖出额(万元) | 龙虎榜净买额(万元) | 龙虎榜总成交额(万元) | 买方机构次数 | 卖方机构次数 | 机构买入净额(万元) | 机构买入总额(万元) | 机构卖出总额(万元) | 近1月(%) | 近3月(%) | 近6月(%) | 近1年(%)
近一年 | 920088 | 科力股份 | 2026-08-21 | 46.20 | 0.87 | 74 | 431401.35 | 458765.18 | -27363.84 | 890166.53 | 71 | 71 | 316.72 | 72756.57 | 72439.84 | -16.00 | 5.43 | 6.96 | 14.78
"""


class TestLhbOrgDailyParse:
    """Phase 17.31 — 机构买卖每日统计 parser（单视图，15 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_org_daily(LHB_ORG_DAILY_MD, "000000", DATE, {})
        assert result["view"] == "lhb_org_daily"
        assert result["scope"] == "机构买卖每日统计"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-09-30"
        assert row["code"] == "000002"
        assert row["name"] == "万科A"
        assert row["close"] == pytest.approx(4.26)
        assert row["change_pct"] == pytest.approx(4.41)
        assert row["buy_orgs"] == pytest.approx(2)
        assert row["sell_orgs"] == pytest.approx(0)
        assert row["buy_amt_wan"] == pytest.approx(17877.05)
        assert row["net_buy_wan"] == pytest.approx(11817.19)
        assert row["accum_amt_wan"] == pytest.approx(515805.24)
        assert row["ratio_pct"] == pytest.approx(2.29)
        assert row["turnover_pct"] == pytest.approx(13.48)
        assert row["freecap_yi"] == pytest.approx(413.86)
        assert "日振幅值" in row["reason"]

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_org_daily"]["parse"] is _parse_lhb_org_daily

    def test_empty(self):
        result = _parse_lhb_org_daily("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_org_daily"


class TestLhbOrgSeatParse:
    """Phase 17.31 — 机构席位追踪 parser（单视图，17 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_org_seat(LHB_ORG_SEAT_MD, "000000", DATE, {})
        assert result["view"] == "lhb_org_seat"
        assert result["scope"] == "机构席位追踪"
        assert result["total"] == 1
        row = result["items"][0]
        assert row["cycle"] == "近一年"
        assert row["code"] == "920088"
        assert row["board"] == "油服工程"
        assert row["close"] == pytest.approx(46.20)
        assert row["amount_wan"] == pytest.approx(761087.10)
        assert row["onlist_times"] == pytest.approx(64)
        assert row["buy_amt_wan"] == pytest.approx(72756.57)
        assert row["buy_times"] == pytest.approx(71)
        assert row["sell_amt_wan"] == pytest.approx(72439.84)
        assert row["net_buy_wan"] == pytest.approx(316.72)
        # 恒等式：净买额 = 买入额 − 卖出额（万元两位小数各自舍入，容差 0.05）
        assert row["net_buy_wan"] == pytest.approx(
            row["buy_amt_wan"] - row["sell_amt_wan"], abs=0.05
        )
        assert row["y1_pct"] == pytest.approx(14.78)

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_org_seat"]["parse"] is _parse_lhb_org_seat

    def test_empty(self):
        result = _parse_lhb_org_seat("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_org_seat"


class TestLhbStockStatisticParse:
    """Phase 17.31 — 个股上榜统计 parser（单视图，20 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_stock_statistic(LHB_STOCK_STAT_MD, "000000", DATE, {})
        assert result["view"] == "lhb_stock_statistic"
        assert result["scope"] == "个股上榜统计"
        assert result["total"] == 1
        row = result["items"][0]
        assert row["cycle"] == "近一年"
        assert row["code"] == "920088"
        assert row["last_date"] == "2026-08-21"
        assert row["close"] == pytest.approx(46.20)
        assert row["onlist_times"] == pytest.approx(74)
        assert row["buy_amt_wan"] == pytest.approx(431401.35)
        assert row["sell_amt_wan"] == pytest.approx(458765.18)
        assert row["net_buy_wan"] == pytest.approx(-27363.84)
        assert row["deal_amt_wan"] == pytest.approx(890166.53)
        # 恒等式：龙虎榜净买额 = 买入额 − 卖出额（万元两位小数各自舍入，容差 0.05）
        assert row["net_buy_wan"] == pytest.approx(
            row["buy_amt_wan"] - row["sell_amt_wan"], abs=0.05
        )
        assert row["org_buy_times"] == pytest.approx(71)
        assert row["org_net_buy_wan"] == pytest.approx(316.72)
        assert row["y1_pct"] == pytest.approx(14.78)

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_stock_statistic"]["parse"] is _parse_lhb_stock_statistic

    def test_empty(self):
        result = _parse_lhb_stock_statistic("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_stock_statistic"


ORG_SURVEY_MD = """# 机构调研明细 | 2026-07-05 起
# Source: 东财 datacenter (机构调研明细)

代码 | 简称 | 调研机构 | 机构类型 | 调研日期 | 公告日期 | 接待方式 | 接待地点
601208 | 东材科技 | 投资者 | - | 2026-09-30 | 2026-10-01 | 业绩说明会,视频录播结合网络文字互动 | 上海证券交易所"上证路演中心"网络平台(http://roadshow.sseinfo.com)
300124 | 汇川技术 | 高观投资 | 投资公司 | 2026-09-28 | 2026-09-30 | 特定对象调研,现场调研 | 线上:电话会议,线下:深圳市龙华区观澜高新技术产业园汇川技术总部大厦
"""


class TestOrgSurveyParse:
    """Phase 17.20 — 机构调研明细 parser（单视图，8 列自标题反解）。"""

    def test_view(self):
        result = _parse_org_survey(ORG_SURVEY_MD, "000000", DATE, {})
        assert result["view"] == "org_survey"
        assert result["trade_date"] == "2026-07-05"  # 标题内首个日期
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "601208"
        assert row["name"] == "东材科技"
        assert row["org"] == "投资者"
        assert row["org_type"] == "-"
        assert row["survey_date"] == "2026-09-30"
        assert row["notice_date"] == "2026-10-01"
        assert row["receive_way"] == "业绩说明会,视频录播结合网络文字互动"
        assert "roadshow.sseinfo.com" in row["receive_place"]
        assert result["items"][1]["org"] == "高观投资"
        assert result["items"][1]["org_type"] == "投资公司"

    def test_registered_structured(self):
        assert FEATURE_TABLE["org_survey"]["parse"] is _parse_org_survey

    def test_empty(self):
        result = _parse_org_survey("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "org_survey"


class TestReportPeriodHelpers:
    """Report-period helpers for 东财 full-market report functions.

    Regression: these features previously received an arbitrary trade date
    (e.g. 20261015) as the akshare ``date`` arg, which returns nothing —
    so 分红送转 / 业绩预告 / 业绩快报 / 机构持股 always came back empty.
    """

    def test_candidates_are_quarter_ends_newest_first(self):
        from datetime import datetime

        from tradingagents.dataflows.a_stock.earnings_forecast import (
            _report_period_candidates,
        )
        got = _report_period_candidates(datetime(2026, 10, 15), n=4)
        assert got == ["20260930", "20260630", "20260331", "20251231"]

    def test_candidates_skip_future_quarter(self):
        from datetime import datetime

        from tradingagents.dataflows.a_stock.dividend_bonus import (
            _report_period_candidates,
        )
        # On Jan 5 the most recent past quarter-end is the prior Dec 31;
        # the current year's Q1 (Mar 31) is still in the future.
        got = _report_period_candidates(datetime(2026, 1, 5), n=3)
        assert got == ["20251231", "20250930", "20250630"]
        assert "20260331" not in got

    def test_all_modules_share_the_helper(self):
        from datetime import datetime

        from tradingagents.dataflows.a_stock import (
            dividend_bonus,
            earnings_forecast,
            institutional_hold,
        )
        for mod in (dividend_bonus, earnings_forecast, institutional_hold):
            assert hasattr(mod, "_report_period_candidates")
            assert mod._report_period_candidates(datetime(2026, 10, 15), n=1) == ["20260930"]

    def test_dividend_column_mapping(self):
        """stock_fhps_em uses 代码/名称/送转股份-*/现金分红-* column names."""
        import pandas as pd

        from tradingagents.dataflows.a_stock.dividend_bonus import _f, _s
        assert _f(float("nan")) == 0.0
        assert _f(None) == 0.0
        assert _f("3.5") == 3.5
        assert _s(pd.NaT) == ""
        assert _s(None) == ""
        assert _s("预披露") == "预披露"


# ── Phase 17.34: 龙虎榜·营业部统计 + 个股两融历史 + 宏观 PPI ─────────────────────

LHB_SEAT_DAILY_MD = """# 每日活跃营业部 | 2026-11-13
# Source: 东财 datacenter (每日活跃营业部)

上榜日期 | 营业部简称 | 营业部全称 | 买入次数 | 卖出次数 | 买入额(万元) | 卖出额(万元) | 净额(万元) | 上榜股
2026-11-13 | 民生证券慈溪影清路证券营业部 | 民生证券股份有限公司慈溪影清路证券营业部 | 1 | 0 | 34427.19 | - | 34427.19 | 文投控股(600715)
2026-11-13 | 国信证券浙江互联网分公司 | 国信证券股份有限公司浙江互联网分公司 | 19 | 7 | 44128.62 | 20769.48 | 23359.14 | 600261 002094 603966
"""

LHB_SEAT_STAT_MD = """# 营业部上榜统计 | 近一月
# Source: 东财 datacenter (营业部上榜统计)

统计周期 | 营业部简称 | 营业部全称 | 上榜次数 | 动用资金总额(万元) | 买入资金(万元) | 买入次数 | 卖出资金(万元) | 卖出次数
近一月 | 深股通专用 | 深股通专用 | 415 | 7727183.23 | 3913574.79 | 414 | 3813608.44 | 414
"""

LHB_SEAT_RETURN_MD = """# 营业部回报排行 | 近一月
# Source: 东财 datacenter (营业部回报排行)

统计周期 | 营业部简称 | 营业部全称 | 上榜后1日平均涨幅(%) | 1日上涨概率(%) | 1日样本数 | 上榜后2日平均涨幅(%) | 2日上涨概率(%) | 2日样本数 | 上榜后3日平均涨幅(%) | 3日上涨概率(%) | 3日样本数 | 上榜后5日平均涨幅(%) | 5日上涨概率(%) | 5日样本数 | 上榜后10日平均涨幅(%) | 10日上涨概率(%) | 10日样本数
近一月 | 西部证券上海分公司 | 西部证券股份有限公司上海分公司 | 10.04 | 100.00 | 1 | 4.84 | 100.00 | 1 | -2.87 | 0.00 | 1 | -12.54 | 0.00 | 1 | -9.32 | 0.00 | 1
"""

MARGIN_STOCK_HIST_MD = """# 个股融资融券历史 | 600519
# Source: 东财 datacenter (个股融资融券历史)

日期 | 融资余额(元) | 融资买入额(元) | 融资偿还额(元) | 融资净买入(元) | 融券余量(股) | 融券余额(元) | 融券卖出量(股) | 融券净卖出(股) | 两融余额(元) | 融资余额占比(%) | 收盘价(元) | 涨跌幅(%)
2026-11-13 | 15058351439.00 | 363428328.00 | 519622701.00 | -156194373.00 | 221350 | 317694801.00 | 10400 | 4800 | 15376046240.00 | 0.84 | 1435.26 | 1.77
2026-11-12 | 15214545810.00 | 371880306.00 | 250843687.00 | 121036619.00 | 216550 | 305393968.50 | 7900 | 2500 | 15519939778.50 | 0.86 | 1410.27 | 0.57
"""

MACRO_PPI_MD = """# 工业生产者出厂价格指数(PPI)
# Source: 东财 datacenter (工业生产者出厂价格指数)

月份 | PPI 当月指数(上年同月=100) | 当月同比增长(%) | 累计指数(上年同期=100)
2026-10 | 105.70 | 5.70 | 102.70
2026-09 | 105.00 | 5.00 | 102.30
"""


class TestLhbSeatDailyParse:
    """Phase 17.34 — 每日活跃营业部 parser（单视图，9 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_seat_daily(LHB_SEAT_DAILY_MD, "000000", DATE, {})
        assert result["view"] == "lhb_seat_daily"
        assert result["scope"] == "每日活跃营业部"
        assert result["trade_date"] == "2026-11-13"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-11-13"
        assert row["abbr"] == "民生证券慈溪影清路证券营业部"
        assert row["full_name"] == "民生证券股份有限公司慈溪影清路证券营业部"
        assert row["buy_times"] == pytest.approx(1)
        assert row["sell_times"] == pytest.approx(0)
        assert row["buy_amt_wan"] == pytest.approx(34427.19)
        assert row["sell_amt_wan"] is None
        assert row["net_amt_wan"] == pytest.approx(34427.19)
        assert row["stock"] == "文投控股(600715)"

    def test_multicode_stock(self):
        """多代码上榜股：去后缀并列，不拼名称。"""
        result = _parse_lhb_seat_daily(LHB_SEAT_DAILY_MD, "000000", DATE, {})
        row = result["items"][1]
        assert row["stock"] == "600261 002094 603966"

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_seat_daily"]["parse"] is _parse_lhb_seat_daily

    def test_empty(self):
        result = _parse_lhb_seat_daily("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_seat_daily"


class TestLhbSeatStatisticParse:
    """Phase 17.34 — 营业部上榜统计 parser（单视图，9 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_seat_statistic(LHB_SEAT_STAT_MD, "000000", DATE, {})
        assert result["view"] == "lhb_seat_statistic"
        assert result["scope"] == "营业部上榜统计"
        assert result["cycle"] == "近一月"
        assert result["total"] == 1
        row = result["items"][0]
        assert row["cycle"] == "近一月"
        assert row["abbr"] == "深股通专用"
        assert row["full_name"] == "深股通专用"
        assert row["onlist_times"] == pytest.approx(415)
        assert row["amount_wan"] == pytest.approx(7727183.23)
        assert row["buy_amt_wan"] == pytest.approx(3913574.79)
        assert row["buy_times"] == pytest.approx(414)
        assert row["sell_amt_wan"] == pytest.approx(3813608.44)
        assert row["sell_times"] == pytest.approx(414)

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_seat_statistic"]["parse"] is _parse_lhb_seat_statistic

    def test_empty(self):
        result = _parse_lhb_seat_statistic("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_seat_statistic"


class TestLhbSeatReturnParse:
    """Phase 17.34 — 营业部回报排行 parser（单视图，18 列自标题反解）。"""

    def test_view(self):
        result = _parse_lhb_seat_return(LHB_SEAT_RETURN_MD, "000000", DATE, {})
        assert result["view"] == "lhb_seat_return"
        assert result["scope"] == "营业部回报排行"
        assert result["cycle"] == "近一月"
        assert result["total"] == 1
        row = result["items"][0]
        assert row["abbr"] == "西部证券上海分公司"
        assert row["full_name"] == "西部证券股份有限公司上海分公司"
        assert row["avg_increase_1d_pct"] == pytest.approx(10.04)
        assert row["rise_prob_1d_pct"] == pytest.approx(100.00)
        assert row["sample_1d"] == pytest.approx(1)
        assert row["avg_increase_2d_pct"] == pytest.approx(4.84)
        assert row["avg_increase_3d_pct"] == pytest.approx(-2.87)
        assert row["avg_increase_5d_pct"] == pytest.approx(-12.54)
        assert row["avg_increase_10d_pct"] == pytest.approx(-9.32)
        assert row["sample_10d"] == pytest.approx(1)

    def test_registered_structured(self):
        assert FEATURE_TABLE["lhb_seat_return"]["parse"] is _parse_lhb_seat_return

    def test_empty(self):
        result = _parse_lhb_seat_return("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "lhb_seat_return"


class TestMarginStockHistParse:
    """Phase 17.34 — 个股融资融券历史 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_margin_stock_hist(MARGIN_STOCK_HIST_MD, "600519", DATE, {})
        assert result["view"] == "margin_stock_hist"
        assert result["code"] == "600519"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-11-13"
        assert row["rz_ye"] == pytest.approx(15058351439.0)
        assert row["rz_buy"] == pytest.approx(363428328.0)
        assert row["rz_repay"] == pytest.approx(519622701.0)
        assert row["rz_net"] == pytest.approx(-156194373.0)
        assert row["rq_vol"] == pytest.approx(221350)
        assert row["rq_ye"] == pytest.approx(317694801.0)
        assert row["rq_sell_vol"] == pytest.approx(10400)
        assert row["rq_net_sell"] == pytest.approx(4800)
        assert row["rzrq_ye"] == pytest.approx(15376046240.0)
        assert row["rz_pct"] == pytest.approx(0.84)
        assert row["close"] == pytest.approx(1435.26)
        assert row["chg_pct"] == pytest.approx(1.77)

    def test_identity(self):
        """恒等式：融资净买入 = 买入 − 偿还；两融余额 = 融资余额 + 融券余额。"""
        result = _parse_margin_stock_hist(MARGIN_STOCK_HIST_MD, "600519", DATE, {})
        row = result["items"][0]
        assert row["rz_net"] == pytest.approx(row["rz_buy"] - row["rz_repay"])
        assert row["rzrq_ye"] == pytest.approx(row["rz_ye"] + row["rq_ye"])

    def test_ticker_normalization(self):
        """代码归一：剥交易所后缀。"""
        result = _parse_margin_stock_hist(MARGIN_STOCK_HIST_MD, "600519.SH", DATE, {})
        assert result["code"] == "600519"

    def test_registered_structured(self):
        assert FEATURE_TABLE["margin_stock_hist"]["parse"] is _parse_margin_stock_hist

    def test_empty(self):
        result = _parse_margin_stock_hist("", "600519", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "margin_stock_hist"


class TestMacroPpiParse:
    """Phase 17.34 — PPI parser（单视图，4 列自标题反解）。"""

    def test_view(self):
        result = _parse_macro_ppi(MACRO_PPI_MD, "000000", DATE, {})
        assert result["view"] == "macro_ppi"
        assert result["scope"] == "工业生产者出厂价格指数"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-10"
        assert row["ppi_index"] == pytest.approx(105.70)
        assert row["ppi_yoy_pct"] == pytest.approx(5.70)
        assert row["ppi_accumulate_index"] == pytest.approx(102.70)
        row2 = result["items"][1]
        assert row2["month"] == "2026-09"
        assert row2["ppi_yoy_pct"] == pytest.approx(5.00)

    def test_registered_structured(self):
        assert FEATURE_TABLE["macro_ppi"]["parse"] is _parse_macro_ppi

    def test_empty(self):
        result = _parse_macro_ppi("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "macro_ppi"


# ── Phase 17.35: 融资融券·板块区间 + 全国股票交易统计 + 个股资金流排名 ─────────────

MARGIN_BOARD_INTERVAL_MD = """# 融资融券板块区间 | 2026-11-13 | 行业 | 3日
# Source: 东财 datacenter (融资融券板块区间)

板块名称 | 融资余额(元) | 融资余额占比(%) | 区间融资买入(元) | 区间融资偿还(元) | 区间融资净买入(元) | 两融余额(元) | 融券余额(元) | 融券余量(股) | 区间融券净卖出(元)
半导体 | 159422468847.00 | 3.14 | 87323713828.00 | 85922342031.00 | 1401371797.00 | 160479112808.86 | 1056643961.86 | 15213334 | 91082448.70
证券Ⅱ | 77648241197.00 | 4.18 | 4327985475.00 | 4362891729.00 | -34906254.00 | 77990676266.22 | 342435069.22 | 43359546 | 24073203.80
"""

STOCK_TRADE_STATISTIC_MD = """# 全国股票交易统计
# Source: 东财 datacenter (全国股票交易统计)

月份 | 沪市总股本(亿股) | 沪市总市值(亿元) | 沪市成交额(亿元) | 沪市成交量(亿股) | 沪市最高 | 沪市最低 | 深市总股本(亿股) | 深市总市值(亿元) | 深市成交额(亿元) | 深市成交量(亿股) | 深市最高 | 深市最低
2026-10 | 51839.60 | 629609.47 | 126677.75 | 7826.56 | 3864.12 | 3574.27 | 27816.48 | 363558.56 | 145039.49 | 9267.59 | 2539.49 | 2227.55
2026-09 | 51858.96 | 682277.99 | 179793.57 | 10202.16 | 3995.18 | 3806.67 | 27796.70 | 424282.74 | 201771.15 | 12236.63 | 2685.44 | 2532.57
"""

STOCK_FUND_FLOW_RANK_MD = """# 个股资金流排名 | 净流入 | f62
# Source: 东财 push2 clist (个股资金流排名)

代码 | 名称 | 最新价(元) | 涨跌幅(%) | 主力净流入(亿) | 主力净占比(%) | 超大单净流入(亿) | 超大单净占比(%) | 大单净流入(亿) | 大单净占比(%) | 中单净流入(亿) | 中单净占比(%) | 小单净流入(亿) | 小单净占比(%)
600410 | 华胜天成 | 14.30 | 10.00 | 10.78 | 42.94 | 11.77 | 46.87 | -0.99 | -3.94 | -5.09 | -20.29 | -5.69 | -22.65
600715 | 文投控股 | 3.40 | 10.03 | 5.39 | 51.60 | 6.60 | 63.16 | -1.21 | -11.56 | -2.26 | -21.68 | -3.13 | -29.92
"""


class TestMarginBoardIntervalParse:
    """Phase 17.35 — 融资融券板块区间 parser（单视图，10 列自标题反解）。"""

    def test_view(self):
        result = _parse_margin_board_interval(MARGIN_BOARD_INTERVAL_MD, "000000", DATE, {})
        assert result["view"] == "margin_board_interval"
        assert result["scope"] == "融资融券板块区间"
        assert result["trade_date"] == "2026-11-13"
        assert result["board_type"] == "行业"
        assert result["interval_type"] == "3日"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["board"] == "半导体"
        assert row["fin_balance"] == pytest.approx(159422468847.0)
        assert row["fin_ratio_pct"] == pytest.approx(3.14)
        assert row["fin_buy"] == pytest.approx(87323713828.0)
        assert row["fin_repay"] == pytest.approx(85922342031.0)
        assert row["fin_netbuy"] == pytest.approx(1401371797.0)
        assert row["margin_balance"] == pytest.approx(160479112808.86)
        assert row["loan_balance"] == pytest.approx(1056643961.86)
        assert row["loan_vol"] == pytest.approx(15213334)
        assert row["loan_netsell"] == pytest.approx(91082448.70)

    def test_identity(self):
        """恒等式：融资净买入 = 买入 − 偿还；两融余额 = 融资余额 + 融券余额。"""
        result = _parse_margin_board_interval(MARGIN_BOARD_INTERVAL_MD, "000000", DATE, {})
        row = result["items"][0]
        assert row["fin_netbuy"] == pytest.approx(row["fin_buy"] - row["fin_repay"])
        assert row["margin_balance"] == pytest.approx(row["fin_balance"] + row["loan_balance"])

    def test_registered_structured(self):
        assert FEATURE_TABLE["margin_board_interval"]["parse"] is _parse_margin_board_interval

    def test_empty(self):
        result = _parse_margin_board_interval("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "margin_board_interval"


class TestStockTradeStatisticParse:
    """Phase 17.35 — 全国股票交易统计 parser（单视图，13 列自标题反解）。"""

    def test_view(self):
        result = _parse_stock_trade_statistic(STOCK_TRADE_STATISTIC_MD, "000000", DATE, {})
        assert result["view"] == "stock_trade_statistic"
        assert result["scope"] == "全国股票交易统计"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["month"] == "2026-10"
        assert row["sh_shares"] == pytest.approx(51839.60)
        assert row["sh_market_cap"] == pytest.approx(629609.47)
        assert row["sh_deal_amount"] == pytest.approx(126677.75)
        assert row["sh_volume"] == pytest.approx(7826.56)
        assert row["sh_high"] == pytest.approx(3864.12)
        assert row["sh_low"] == pytest.approx(3574.27)
        assert row["sz_market_cap"] == pytest.approx(363558.56)
        assert row["sz_deal_amount"] == pytest.approx(145039.49)
        assert row["sz_high"] == pytest.approx(2539.49)
        assert row["sz_low"] == pytest.approx(2227.55)

    def test_registered_structured(self):
        assert FEATURE_TABLE["stock_trade_statistic"]["parse"] is _parse_stock_trade_statistic

    def test_empty(self):
        result = _parse_stock_trade_statistic("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "stock_trade_statistic"


class TestStockFundFlowRankParse:
    """Phase 17.35 — 个股资金流排名 parser（单视图，14 列自标题反解）。"""

    def test_view(self):
        result = _parse_stock_fund_flow_rank(STOCK_FUND_FLOW_RANK_MD, "000000", DATE, {})
        assert result["view"] == "stock_fund_flow_rank"
        assert result["scope"] == "个股资金流排名"
        assert result["sort"] == "main"
        assert result["order"] == "desc"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["code"] == "600410"
        assert row["name"] == "华胜天成"
        assert row["price"] == pytest.approx(14.30)
        assert row["change_pct"] == pytest.approx(10.00)
        assert row["main_yi"] == pytest.approx(10.78)
        assert row["main_pct"] == pytest.approx(42.94)
        assert row["super_yi"] == pytest.approx(11.77)
        assert row["big_yi"] == pytest.approx(-0.99)
        assert row["mid_yi"] == pytest.approx(-5.09)
        assert row["small_yi"] == pytest.approx(-5.69)

    def test_identity(self):
        """恒等式：主力 = 超大单 + 大单；主力 + 中单 + 小单 ≈ 0。"""
        result = _parse_stock_fund_flow_rank(STOCK_FUND_FLOW_RANK_MD, "000000", DATE, {})
        row = result["items"][0]
        assert row["main_yi"] == pytest.approx(row["super_yi"] + row["big_yi"], abs=0.01)
        assert row["main_yi"] + row["mid_yi"] + row["small_yi"] == pytest.approx(0.0, abs=0.01)

    def test_registered_structured(self):
        assert FEATURE_TABLE["stock_fund_flow_rank"]["parse"] is _parse_stock_fund_flow_rank

    def test_empty(self):
        result = _parse_stock_fund_flow_rank("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "stock_fund_flow_rank"


# ── Phase 17.36: 融资融券·市场历史 + 股东/高管增减持·市场概况 ─────────────────────

MARGIN_MARKET_HIST_MD = """# 融资融券市场历史 | 沪证
# Source: 东财 datacenter (融资融券市场历史)

日期 | 融资余额(元) | 融资买入额(元) | 融资偿还额(元) | 融资净买入(元) | 融券余量(股) | 融券余额(元) | 融券卖出量(股) | 两融余额(元) | 融资余额占比(%) | 指数收盘 | 指数涨跌幅(%)
2026-11-13 | 1169263907994.00 | 73820243959.00 | 82492029916.00 | -8671785957.00 | 3280877896 | 18956484180.00 | 131775250 | 1188220392174.00 | 2.04 | 3634.35 | -0.59
2026-11-12 | 1177935693951.00 | 90323568835.00 | 89137854205.00 | 1185714630.00 | 3206501978 | 18743277821.00 | 74348018 | 1196678971772.00 | 2.05 | 3655.83 | -0.67
"""

HOLDER_CHANGE_SUMMARY_MD = """# 增减持市场概况 | 股东增减持 | 日
# Source: 东财 datacenter (增减持市场概况-股东增减持)

日期 | 增持金额(万元) | 增持次数 | 减持金额(万元) | 减持次数 | 净变动金额(万元) | 增持股数(万股) | 减持股数(万股) | 净变动股数(万股) | 沪深300收盘 | 沪深300涨跌幅(%)
2026-11-10 | 145782.80 | 5 | 19782.33 | 4 | 126000.46 | 1317.15 | 2299.26 | -982.11 | 4059.11 | 0.07
2026-11-09 | 9617.24 | 4 | 24604.91 | 7 | -14987.67 | 223.46 | 335.83 | -112.37 | 4056.05 | -0.08
"""


class TestMarginMarketHistParse:
    """Phase 17.36 — 融资融券市场历史 parser（单视图，12 列自标题反解）。"""

    def test_view(self):
        result = _parse_margin_market_hist(MARGIN_MARKET_HIST_MD, "000000", DATE, {})
        assert result["view"] == "margin_market_hist"
        assert result["scope"] == "融资融券市场历史"
        assert result["market"] == "sh"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-11-13"
        assert row["rz_ye"] == pytest.approx(1169263907994.0)
        assert row["rz_buy"] == pytest.approx(73820243959.0)
        assert row["rz_repay"] == pytest.approx(82492029916.0)
        assert row["rz_net"] == pytest.approx(-8671785957.0)
        assert row["rq_vol"] == pytest.approx(3280877896)
        assert row["rq_ye"] == pytest.approx(18956484180.0)
        assert row["rq_sell_vol"] == pytest.approx(131775250)
        assert row["rzrq_ye"] == pytest.approx(1188220392174.0)
        assert row["rz_pct"] == pytest.approx(2.04)
        assert row["index_close"] == pytest.approx(3634.35)
        assert row["index_chg_pct"] == pytest.approx(-0.59)

    def test_identity(self):
        """恒等式：融资净买入 = 买入 − 偿还；两融余额 = 融资余额 + 融券余额。"""
        result = _parse_margin_market_hist(MARGIN_MARKET_HIST_MD, "000000", DATE, {})
        row = result["items"][0]
        assert row["rz_net"] == pytest.approx(row["rz_buy"] - row["rz_repay"])
        assert row["rzrq_ye"] == pytest.approx(row["rz_ye"] + row["rq_ye"])

    def test_sz_market(self):
        result = _parse_margin_market_hist(
            MARGIN_MARKET_HIST_MD.replace("沪证", "深证"), "000000", DATE, {}
        )
        assert result["market"] == "sz"

    def test_registered_structured(self):
        assert FEATURE_TABLE["margin_market_hist"]["parse"] is _parse_margin_market_hist

    def test_empty(self):
        result = _parse_margin_market_hist("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "margin_market_hist"


class TestHolderChangeSummaryParse:
    """Phase 17.36 — 增减持市场概况 parser（单视图，11 列自标题反解）。"""

    def test_view(self):
        result = _parse_holder_change_summary(HOLDER_CHANGE_SUMMARY_MD, "000000", DATE, {})
        assert result["view"] == "holder_change_summary"
        assert result["scope"] == "增减持市场概况"
        assert result["kind"] == "shareholder"
        assert result["period"] == "day"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-11-10"
        assert row["increase_amt_wan"] == pytest.approx(145782.80)
        assert row["increase_times"] == pytest.approx(5)
        assert row["decrease_amt_wan"] == pytest.approx(19782.33)
        assert row["decrease_times"] == pytest.approx(4)
        assert row["net_amt_wan"] == pytest.approx(126000.46)
        assert row["increase_shares_wan"] == pytest.approx(1317.15)
        assert row["decrease_shares_wan"] == pytest.approx(2299.26)
        assert row["net_shares_wan"] == pytest.approx(-982.11)
        assert row["hs300_close"] == pytest.approx(4059.11)
        assert row["hs300_chg_pct"] == pytest.approx(0.07)

    def test_identity(self):
        """恒等式：净变动 = 增持 − 减持（金额与股数双验证）。"""
        result = _parse_holder_change_summary(HOLDER_CHANGE_SUMMARY_MD, "000000", DATE, {})
        row = result["items"][0]
        assert row["net_amt_wan"] == pytest.approx(row["increase_amt_wan"] - row["decrease_amt_wan"], abs=0.01)
        assert row["net_shares_wan"] == pytest.approx(row["increase_shares_wan"] - row["decrease_shares_wan"], abs=0.01)

    def test_executive_kind(self):
        result = _parse_holder_change_summary(
            HOLDER_CHANGE_SUMMARY_MD.replace("股东增减持 | 日", "高管持股 | 月"),
            "000000", DATE, {},
        )
        assert result["kind"] == "executive"
        assert result["period"] == "month"

    def test_registered_structured(self):
        assert FEATURE_TABLE["holder_change_summary"]["parse"] is _parse_holder_change_summary

    def test_empty(self):
        result = _parse_holder_change_summary("", "000000", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "holder_change_summary"


# ── Phase 17.37: 十大股东 + 两融市场历史 total 扩展 ──────────────────────────────

TOP_HOLDERS_MD = """# 十大股东 | 600519
# Source: 东财 datacenter (十大股东)

报告期 | 排名 | 股东名称 | 股份类型 | 持股数量(股) | 持股比例(%) | 持股市值(亿) | 持股变动
2026-09-30 | 1 | 中国贵州茅台酒厂(集团)有限责任公司 | 流通A股 | 681282935 | 54.50 | 8574.76 | 不变
2026-09-30 | 3 | 香港中央结算有限公司 | 流通A股 | 55263682 | 4.42 | 695.56 | 1552026
"""


class TestTopHoldersParse:
    """Phase 17.37 — 十大股东 parser（单视图，8 列自标题反解）。"""

    def test_view(self):
        result = _parse_top_holders(TOP_HOLDERS_MD, "600519", DATE, {})
        assert result["view"] == "top_holders"
        assert result["scope"] == "十大股东"
        assert result["code"] == "600519"
        assert result["total"] == 2
        row = result["items"][0]
        assert row["date"] == "2026-09-30"
        assert row["rank"] == pytest.approx(1)
        assert row["holder_name"] == "中国贵州茅台酒厂(集团)有限责任公司"
        assert row["shares_type"] == "流通A股"
        assert row["hold_num"] == pytest.approx(681282935)
        assert row["hold_ratio_pct"] == pytest.approx(54.50)
        assert row["mkt_cap_yi"] == pytest.approx(8574.76)
        assert row["change"] == "不变"

    def test_ratio_cross_check(self):
        """互证：持股比例 = 持股数量 ÷ 总股本（茅台 1250081601 股）。"""
        result = _parse_top_holders(TOP_HOLDERS_MD, "600519", DATE, {})
        row = result["items"][0]
        assert row["hold_ratio_pct"] == pytest.approx(row["hold_num"] / 1250081601 * 100, abs=0.01)

    def test_ticker_normalization(self):
        """代码归一：剥交易所后缀。"""
        result = _parse_top_holders(TOP_HOLDERS_MD, "600519.SH", DATE, {})
        assert result["code"] == "600519"

    def test_registered_structured(self):
        assert FEATURE_TABLE["top_holders"]["parse"] is _parse_top_holders

    def test_empty(self):
        result = _parse_top_holders("", "600519", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "top_holders"


class TestMarginMarketHistTotal:
    """Phase 17.37 — margin_market_hist market=total（LSHJ 全市场含北交所）。"""

    def test_total_market(self):
        md = MARGIN_MARKET_HIST_MD.replace("沪证", "全市场合计")
        result = _parse_margin_market_hist(md, "000000", DATE, {})
        assert result["market"] == "total"


# ── Phase 17.68: 大笔成交复盘（腾讯 T-1 分笔） ────────────────────────────────

TICK_BIG_TRADES_MD = """# 大笔成交复盘 | sh600519
# Source: 腾讯分笔 (腾讯分笔)

时间 | 方向 | 价格(元) | 成交量(手) | 成交额(万)
15:00:00 | 中性 | 1472.36 | 446 | 6566.7
14:56:57 | 卖出 | 1476.00 | 14 | 205.2
14:56:42 | 买入 | 1476.50 | 16 | 237.6
"""


class TestTickBigTradesParse:
    """Phase 17.68 — 大笔成交复盘 parser（单视图，5 列自标题反解）。"""

    def test_view(self):
        result = _parse_tick_big_trades(TICK_BIG_TRADES_MD, "600519", DATE, {})
        assert result["view"] == "tick_big_trades"
        assert result["scope"] == "大笔成交复盘"
        assert result["total"] == 3
        row = result["items"][0]
        assert row["time"] == "15:00:00"
        assert row["side"] == "中性"
        assert row["price"] == pytest.approx(1472.36)
        assert row["vol"] == pytest.approx(446)
        assert row["amount_wan"] == pytest.approx(6566.7)

    def test_directions(self):
        result = _parse_tick_big_trades(TICK_BIG_TRADES_MD, "600519", DATE, {})
        sides = [row["side"] for row in result["items"]]
        assert sides == ["中性", "卖出", "买入"]

    def test_registered_structured(self):
        assert FEATURE_TABLE["tick_big_trades"]["parse"] is _parse_tick_big_trades

    def test_empty(self):
        result = _parse_tick_big_trades("", "600519", DATE, {})
        assert result["items"] == []
        assert result["total"] == 0
        assert result["view"] == "tick_big_trades"
