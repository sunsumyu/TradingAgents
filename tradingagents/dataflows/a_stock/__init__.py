"""A-share data vendor — facade over sub-modules.

Zero third-party data dependency (no akshare). All sources are direct HTTP APIs
or mootdx TCP.

Re-exports all 21 public functions so that
``from tradingagents.dataflows import a_stock as _a_stock`` continues to work
unchanged after the split of the original monolithic ``a_stock.py``.
"""

from .analyst_rating import get_analyst_rating
from .block_trade import (
    get_block_trade_detail,
    get_block_trade_industry,
    get_block_trade_market_stat,
)
from .chip_distribution import (
    compute_chip_distribution,
    get_chip_distribution,
    get_chip_distribution_structured,
)
from .dividend_bonus import get_dividend_bonus
from .earnings_forecast import get_earnings_express, get_earnings_forecast
from .eastmoney import (
    get_concept_blocks,
    get_dragon_tiger_board,
    get_dragon_tiger_board_structured,
    get_fund_flow,
    get_fund_flow_structured,
    get_fundamentals,
    get_global_news,
    get_indicators,
    get_industry_comparison,
    get_lockup_expiry,
    get_seat_activity_analysis,
    get_stock_activity_analysis,
)

# TongDaXin Phase 2: 基金数据/产业链/行业数据/宏观分析
from .fund_data import (
    get_fund_announcement,
    get_fund_data_overview,
    get_fund_open_info,
    get_fund_purchase,
    get_fund_scale,
)
from .futures_position import get_futures_position
from .industry_chain import (
    get_industry_chain_categories,
    get_industry_chain_chains,
    get_industry_chain_overview,
)
from .industry_data import (
    get_industry_commodity,
    get_industry_data_overview,
    get_industry_detail,
    get_industry_list,
)
from .institutional_hold import get_institutional_hold
from .investment_calendar import get_investment_calendar
from .ipo_center import get_ipo_declaration, get_ipo_listing
from .macro_analysis import (
    get_macro_cpi,
    get_macro_gdp,
    get_macro_list,
    get_macro_overview,
    get_macro_pmi,
)
from .margin_trading import (
    get_margin_detail,
    get_margin_detail_structured,
    get_margin_industry,
    get_margin_industry_structured,
    get_margin_market_stat,
    get_margin_market_stat_structured,
)
from .market_overview import (
    get_board_ranking,
    get_index_trends,
    get_market_breadth,
    get_market_news,
    get_market_overview,
    get_stock_ranking,
)
from .market_stats import get_market_statistics
from .mootdx_client import get_insider_change_chart, get_insider_transactions, reset_mootdx_client
from .northbound_flow import (
    get_northbound_flow,
    get_northbound_flow_structured,
)
from .ohlcv import get_stock_data, load_ohlcv_astock
from .sina_finance import (
    get_balance_sheet,
    get_cashflow,
    get_income_statement,
    get_news,
)
from .stock_info_panel import get_stock_info_panel

# TongDaXin reference data (调研互动/备查资料/三板/港股/美股)
from .survey_reference import (
    get_company_name_changes,
    get_st_changes,
    get_survey_interaction,
)
from .tdx_reference import (
    get_hk_ipo,
    get_neeq_abnormal_trade,
    get_us_ipo,
)
from .tencent_quote import get_realtime_quotes
from .tonghuashun import get_hot_stocks, get_profit_forecast

# Also re-export helpers used by other modules (e.g. stockstats_utils)
from .utils import get_prefix as _get_prefix, normalize_ticker, reject_non_a_share, resolve_ticker

__all__ = [
    # Utilities
    "resolve_ticker",
    "reject_non_a_share",
    "normalize_ticker",
    # mootdx
    "reset_mootdx_client",
    # Tencent
    "get_realtime_quotes",
    # OHLCV
    "get_stock_data",
    "load_ohlcv_astock",
    # Eastmoney / Baidu PAE
    "get_indicators",
    "get_fundamentals",
    "get_concept_blocks",
    "get_fund_flow",
    "get_fund_flow_structured",
    "get_dragon_tiger_board",
    "get_dragon_tiger_board_structured",
    "get_lockup_expiry",
    "get_industry_comparison",
    "get_global_news",
    "get_seat_activity_analysis",
    "get_stock_activity_analysis",
    "get_insider_transactions",
    "get_insider_change_chart",
    # Sina Finance
    "get_balance_sheet",
    "get_cashflow",
    "get_income_statement",
    "get_news",
    # 同花顺
    "get_profit_forecast",
    "get_hot_stocks",
    # Chip distribution
    "compute_chip_distribution",
    "get_chip_distribution",
    "get_chip_distribution_structured",
    # Northbound flow
    "get_northbound_flow",
    "get_northbound_flow_structured",
    # IPO center (Phase 7)
    "get_ipo_declaration",
    "get_ipo_listing",
    # Margin trading (Phase 7)
    "get_margin_detail",
    "get_margin_market_stat",
    "get_margin_industry",
    # Investment calendar (Phase 7)
    "get_investment_calendar",
    # Block trade (Phase 9)
    "get_block_trade_detail",
    "get_block_trade_industry",
    "get_block_trade_market_stat",
    # Dividend bonus (Phase 9)
    "get_dividend_bonus",
    # Earnings forecast (Phase 9)
    "get_earnings_forecast",
    "get_earnings_express",
    # Analyst rating (Phase 9)
    "get_analyst_rating",
    # Institutional hold (Phase 9)
    "get_institutional_hold",
    # TongDaXin reference data
    "get_survey_interaction",
    "get_company_name_changes",
    "get_st_changes",
    "get_neeq_abnormal_trade",
    "get_hk_ipo",
    "get_us_ipo",
    "get_futures_position",
    "get_market_statistics",
]
