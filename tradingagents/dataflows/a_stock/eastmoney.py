"""东方财富 (Eastmoney) data vendor.

Unified helper for datacenter-web + push2 APIs with anti-ban throttling.
Functions: concept blocks, fund flow, dragon tiger board, lockup expiry, industry comparison.
"""

from __future__ import annotations

import logging
import os
import random
import time
from typing import Annotated
from datetime import datetime

import pandas as pd

from .http_client import default_client
from .utils import (
    _UA,
    get_prefix,
    normalize_ticker,
    is_historical,
    market_today,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Eastmoney anti-ban: throttle
# ---------------------------------------------------------------------------

_EM_MIN_INTERVAL = float(os.environ.get("EM_MIN_INTERVAL", "1.0"))
_em_last_call = [0.0]

# Eastmoney datacenter-web API base URL
_DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def _em_get(url, params=None, headers=None, timeout=15, retries=3, **kwargs):
    """东财统一请求入口：自动节流 + 默认 UA + 重试。"""
    wait = _EM_MIN_INTERVAL - (time.time() - _em_last_call[0])
    if wait > 0:
        time.sleep(wait + random.uniform(0.1, 0.5))

    resp = default_client.get(url, params=params, headers=headers, timeout=timeout)
    _em_last_call[0] = time.time()
    return resp


def _eastmoney_datacenter(
    report_name: str,
    columns: str = "ALL",
    filter_str: str = "",
    page_size: int = 50,
    page_number: int = 1,
    sort_columns: str = "",
    sort_types: str = "-1",
) -> list[dict]:
    """东财数据中心统一查询 — 龙虎榜/解禁 共用."""
    params = {
        "reportName": report_name,
        "columns": columns,
        "filter": filter_str,
        "pageNumber": str(page_number),
        "pageSize": str(page_size),
        "sortColumns": sort_columns,
        "sortTypes": sort_types,
        "source": "WEB",
        "client": "WEB",
    }
    r = _em_get(_DATACENTER_URL, params=params, timeout=15)
    d = r.json()
    if d.get("result") and d["result"].get("data"):
        return d["result"]["data"]
    return []


def _eastmoney_datacenter_all_pages(
    report_name: str,
    columns: str = "ALL",
    filter_str: str = "",
    page_size: int = 500,
    sort_columns: str = "",
    sort_types: str = "-1",
    max_pages: int = 20,
) -> list[dict]:
    """东财数据中心分页全量查询。"""
    all_data: list[dict] = []
    for page in range(1, max_pages + 1):
        data = _eastmoney_datacenter(
            report_name,
            columns=columns,
            filter_str=filter_str,
            page_size=page_size,
            page_number=page,
            sort_columns=sort_columns,
            sort_types=sort_types,
        )
        if not data:
            break
        all_data.extend(data)
        if len(data) < page_size:
            break
    return all_data


# ---------------------------------------------------------------------------
# Baidu PAE helpers (concept blocks)
# ---------------------------------------------------------------------------

_BAIDU_PAE_HEADERS = {
    "Host": "finance.pae.baidu.com",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) "
        "Gecko/20100101 Firefox/110.0"
    ),
    "Accept": "application/vnd.finance-web.v1+json",
    "Origin": "https://gushitong.baidu.com",
    "Referer": "https://gushitong.baidu.com/",
}


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def get_concept_blocks(
    ticker: Annotated[str, "A-stock code (e.g. 688017)"],
) -> str:
    """Get concept/sector/region blocks that a stock belongs to (百度股市通)."""
    code = normalize_ticker(ticker)

    try:
        url = (
            "https://finance.pae.baidu.com/api/getrelatedblock"
            f'?stock=[{{"code":"{code}","market":"ab","type":"stock"}}]'
            "&finClientType=pc"
        )
        r = default_client.get(url, headers=_BAIDU_PAE_HEADERS, timeout=10)
        d = r.json()

        if str(d.get("ResultCode", -1)) != "0":
            return (
                f"Baidu PAE error: ResultCode={d.get('ResultCode')} "
                f"{d.get('ResultMsg', '')}"
            )

        result = d.get("Result", {})
        categories = result.get(code, [])
        if not categories:
            return f"No concept/block data for {code}"

        lines = [
            f"# Concept & Sector Blocks for {code} (A-stock)",
            f"# Source: 百度股市通 (Baidu PAE)",
            f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]

        concept_names: list[str] = []

        for cat in categories:
            cat_name = cat.get("name", "")
            items = cat.get("list", [])
            if not items:
                continue
            lines.append(f"## {cat_name}")
            for item in items:
                name = item.get("name", "")
                ratio = item.get("ratio", "")
                desc = item.get("describe", "")
                suffix = f" ({desc})" if desc else ""
                lines.append(f"  {name}{suffix}: {ratio}")
                if cat_name == "概念":
                    concept_names.append(name)

        if concept_names:
            lines.append(f"\nConcept tags: {' / '.join(concept_names)}")

        return "\n".join(lines)

    except Exception as e:
        return f"Error fetching concept blocks for {code}: {str(e)}"


def get_fund_flow_structured(
    ticker: str,
    curr_date: str,
    include_history: bool = True,
) -> tuple[dict[str, Any], str]:
    """Get individual stock fund flow in dual-track format (structured dict + markdown)."""
    code = normalize_ticker(ticker)
    secid = f"1.{code}" if code.startswith("6") else f"0.{code}"
    lines = [
        f"# Fund Flow for {code} (A-stock)",
        f"# Source: 东财 push2 (Eastmoney)",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]

    historical = is_historical(curr_date)
    if historical:
        lines.append(
            f"（分析日期 {curr_date} 早于今天，已略去实时分钟资金流——"
            f"那是今天的盘中数据，不是 {curr_date} 当天的。）\n"
        )

    klines = []
    main_net: float | None = None
    try:
        url_rt = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
        params_rt = {
            "secid": secid, "klt": 1,
            "fields1": "f1,f2,f3,f7",
            "fields2": "f51,f52,f53,f54,f55,f56,f57",
        }
        if not historical:
            r = _em_get(url_rt, params=params_rt, timeout=10)
            d = r.json()
            klines = d.get("data", {}).get("klines", [])

        if klines:
            lines.append(
                "## Realtime Minute Flow "
                "(主力/小单/中单/大单/超大单 净流入, 元)"
            )
            for line in klines[-10:]:
                parts = line.split(",")
                if len(parts) >= 6:
                    lines.append(
                        f"  {parts[0]}: "
                        f"主力={float(parts[1])/1e4:.0f}万 "
                        f"大单={float(parts[4])/1e4:.0f}万 "
                        f"超大单={float(parts[5])/1e4:.0f}万"
                    )

            last_parts = klines[-1].split(",")
            if len(last_parts) >= 2:
                main_net = float(last_parts[1])
                lines.append(
                    f"\nClose: 主力净流入={main_net/1e4:.0f}万元"
                )
                if main_net > 0:
                    lines.append("Signal: Net main force INFLOW (bullish)")
                elif main_net < 0:
                    lines.append("Signal: Net main force OUTFLOW (bearish)")
        else:
            lines.append("No realtime fund flow (non-trading hours or holiday)")

        hist_klines = []
        if include_history:
            url_hist = (
                "https://push2his.eastmoney.com"
                "/api/qt/stock/fflow/daykline/get"
            )
            hist_limit = 20
            if historical:
                gap_days = (market_today() - datetime.strptime(
                    str(curr_date)[:10], "%Y-%m-%d").date()).days
                hist_limit = min(500, 20 + int(gap_days * 0.7) + 20)
            params_hist = {
                "secid": secid, "lmt": hist_limit, "klt": 101,
                "fields1": "f1,f2,f3,f7",
                "fields2": "f51,f52,f53,f54,f55,f56,f57",
            }
            rh = _em_get(url_hist, params=params_hist, timeout=10)
            dh = rh.json()
            hist_klines = dh.get("data", {}).get("klines", [])

            if historical:
                cutoff = str(curr_date)[:10]
                hist_klines = [
                    k for k in hist_klines if k.split(",")[0][:10] <= cutoff
                ]
                hist_klines = hist_klines[-20:]

            if historical and not hist_klines:
                lines.append(
                    f"\n## Historical Daily Fund Flow\n"
                    f"（{str(curr_date)[:10]} 及之前的资金流未能取到：该接口只提供"
                    f"从今天回溯的窗口，分析日过早时可能已超出可回溯范围。）"
                )
            elif hist_klines:
                lines.append(
                    f"\n## Historical Daily Fund Flow "
                    f"(last {len(hist_klines)} trading days"
                    + (f", 截至 {str(curr_date)[:10]}" if historical else "")
                    + ")"
                )
                lines.append(
                    "Date | 主力净流入(万) | 大单(万) "
                    "| 中单(万) | 小单(万) | 超大单(万)"
                )
                for line in hist_klines:
                    parts = line.split(",")
                    if len(parts) >= 6:
                        lines.append(
                            f"  {parts[0]} "
                            f"| main={float(parts[1])/1e4:.0f} "
                            f"| large={float(parts[4])/1e4:.0f} "
                            f"| mid={float(parts[3])/1e4:.0f} "
                            f"| small={float(parts[2])/1e4:.0f} "
                            f"| super={float(parts[5])/1e4:.0f}"
                        )

        # Build structured data
        dates: list[str] = []
        main_force: list[float] = []
        retail: list[float] = []
        large: list[float] = []
        super_large: list[float] = []

        for line in hist_klines:
            parts = line.split(",")
            if len(parts) >= 6:
                d_str = parts[0][:10]
                m = round(float(parts[1]) / 1e4)
                s = round(float(parts[2]) / 1e4)
                mid = round(float(parts[3]) / 1e4)
                l = round(float(parts[4]) / 1e4)
                sup = round(float(parts[5]) / 1e4)

                dates.append(d_str)
                main_force.append(float(m))
                retail.append(float(s + mid))
                large.append(float(l))
                super_large.append(float(sup))

        structured = {
            "dates": dates,
            "mainForce": main_force,
            "retail": retail,
            "large": large,
            "super": super_large,
            "close_main_net": main_net,
        }
        return structured, "\n".join(lines)

    except Exception as e:
        err_msg = f"Error fetching fund flow for {code}: {str(e)}"
        return {"dates": [], "mainForce": [], "retail": [], "error": err_msg}, err_msg


def get_fund_flow(
    ticker: Annotated[str, "A-stock code"],
    curr_date: Annotated[str, "Date YYYY-MM-DD"],
    include_history: Annotated[
        bool, "Include historical daily fund flow (last 20 days)"
    ] = True,
) -> str:
    """Get individual stock fund flow from 东财 push2 (Agent markdown facade)."""
    _, md = get_fund_flow_structured(ticker, curr_date, include_history=include_history)
    return md


def build_dragon_tiger_data(
    appearances_raw: list[dict],
    buy_seats_raw: list[dict],
    sell_seats_raw: list[dict],
) -> dict[str, Any]:
    """Convert raw Eastmoney responses into structured DragonTigerData dict."""
    appearances = []
    for row in appearances_raw:
        net_buy = round((row.get("BILLBOARD_NET_AMT") or 0) / 10000, 1)
        turnover = round(float(row.get("TURNOVERRATE") or 0), 2)
        appearances.append({
            "date": str(row.get("TRADE_DATE", ""))[:10],
            "reason": row.get("EXPLANATION", ""),
            "net_buy_wan": round(net_buy),
            "turnover_rate": turnover,
        })

    buy_seats = []
    inst_buy = 0.0
    for row in buy_seats_raw[:5]:
        b = round((row.get("BUY") or 0) / 10000, 1)
        s = round((row.get("SELL") or 0) / 10000, 1)
        name = row.get("OPERATEDEPT_NAME", "")
        is_inst = "机构专用" in name
        if is_inst:
            inst_buy += b
        buy_seats.append({
            "name": name,
            "side": "buy",
            "buy_wan": b,
            "sell_wan": s,
            "net_wan": round(b - s, 1),
            "is_institution": is_inst,
        })

    sell_seats = []
    inst_sell = 0.0
    for row in sell_seats_raw[:5]:
        b = round((row.get("BUY") or 0) / 10000, 1)
        s = round((row.get("SELL") or 0) / 10000, 1)
        name = row.get("OPERATEDEPT_NAME", "")
        is_inst = "机构专用" in name
        if is_inst:
            inst_sell += s
        sell_seats.append({
            "name": name,
            "side": "sell",
            "buy_wan": b,
            "sell_wan": s,
            "net_wan": round(b - s, 1),
            "is_institution": is_inst,
        })

    return {
        "appearances": appearances,
        "buy_seats": buy_seats,
        "sell_seats": sell_seats,
        "inst_buy_wan": inst_buy if (inst_buy > 0 or inst_sell > 0) else None,
        "inst_sell_wan": inst_sell if (inst_buy > 0 or inst_sell > 0) else None,
    }


def format_dragon_tiger_markdown(
    code: str,
    trade_date: str,
    look_back_days: int,
    data: dict[str, Any],
    latest_date: str = "",
    error_note: str = "",
) -> str:
    """Format structured dragon tiger data as standard Markdown for agents."""
    lines = [f"# 龙虎榜数据 | {code} | {trade_date} (近{look_back_days}日)"]
    if error_note:
        lines.append(f"龙虎榜列表查询失败: {error_note}")
        return "\n".join(lines)

    apps = data.get("appearances", [])
    if not apps:
        lines.append(f"\n近{look_back_days}日未上龙虎榜。")
    else:
        lines.append(f"\n## 上榜记录 ({len(apps)} 次)")
        lines.append("日期 | 原因 | 净买入(万) | 换手率")
        for app in apps:
            lines.append(
                f"  {app['date']} "
                f"| {app['reason']} "
                f"| {app['net_buy_wan']:.0f} "
                f"| {app['turnover_rate']:.2f}%"
            )

    buy_seats = data.get("buy_seats", [])
    sell_seats = data.get("sell_seats", [])
    if buy_seats or sell_seats:
        lines.append(f"\n## 最近上榜席位明细 ({latest_date})")
        if buy_seats:
            lines.append("\n### 买入席位 TOP5")
            lines.append("营业部 | 买入(万) | 卖出(万) | 净额(万)")
            for s in buy_seats:
                lines.append(
                    f"  {s['name']} "
                    f"| {s['buy_wan']:.1f} "
                    f"| {s['sell_wan']:.1f} "
                    f"| {s['net_wan']:.1f}"
                )
        if sell_seats:
            lines.append("\n### 卖出席位 TOP5")
            lines.append("营业部 | 买入(万) | 卖出(万) | 净额(万)")
            for s in sell_seats:
                lines.append(
                    f"  {s['name']} "
                    f"| {s['buy_wan']:.1f} "
                    f"| {s['sell_wan']:.1f} "
                    f"| {s['net_wan']:.1f}"
                )

    inst_buy = data.get("inst_buy_wan")
    inst_sell = data.get("inst_sell_wan")
    if inst_buy is not None or inst_sell is not None:
        lines.append(f"\n## 机构资金")
        lines.append(f"  买入 {inst_buy or 0:.0f} 万 | 卖出 {inst_sell or 0:.0f} 万 | 净额 {(inst_buy or 0) - (inst_sell or 0):.0f} 万")

    return "\n".join(lines)


def get_dragon_tiger_board_structured(
    ticker: str,
    trade_date: str,
    look_back_days: int = 30,
) -> tuple[dict[str, Any], str]:
    """Get dragon-tiger board (龙虎榜) appearances and seat details in dual-track format."""
    code = normalize_ticker(ticker)
    end_dt = datetime.strptime(trade_date, "%Y-%m-%d")
    start_dt = end_dt - pd.Timedelta(days=look_back_days)
    start_date_str = start_dt.strftime("%Y-%m-%d")

    data: list[dict] = []
    error_note = ""
    try:
        data = _eastmoney_datacenter(
            "RPT_DAILYBILLBOARD_DETAILSNEW",
            filter_str=(
                f"(TRADE_DATE>='{start_date_str}')"
                f"(TRADE_DATE<='{trade_date}')"
                f"(SECURITY_CODE=\"{code}\")"
            ),
            page_size=50,
            sort_columns="TRADE_DATE",
            sort_types="-1",
        )
    except Exception as e:
        error_note = str(e)

    buy_data: list[dict] = []
    sell_data: list[dict] = []
    latest_date = ""
    if data:
        try:
            latest_date = str(data[0].get("TRADE_DATE", ""))[:10]
            buy_data = _eastmoney_datacenter(
                "RPT_BILLBOARD_DAILYDETAILSBUY",
                filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
                page_size=10,
                sort_columns="BUY",
                sort_types="-1",
            )
            sell_data = _eastmoney_datacenter(
                "RPT_BILLBOARD_DAILYDETAILSSELL",
                filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
                page_size=10,
                sort_columns="SELL",
                sort_types="-1",
            )
        except Exception as e:
            logger.warning("席位明细查询失败: %s", e)

    structured = build_dragon_tiger_data(data, buy_data, sell_data)
    md = format_dragon_tiger_markdown(code, trade_date, look_back_days, structured, latest_date, error_note)
    return structured, md


def get_dragon_tiger_board(
    ticker: str,
    trade_date: str,
    look_back_days: int = 30,
) -> str:
    """Get dragon-tiger board (龙虎榜) appearances and seat details (Agent markdown facade)."""
    _, md = get_dragon_tiger_board_structured(ticker, trade_date, look_back_days)
    return md


def get_lockup_expiry(
    ticker: str,
    trade_date: str,
    forward_days: int = 90,
) -> str:
    """Get lockup expiry schedule for a stock."""
    code = normalize_ticker(ticker)
    lines = [f"# 限售解禁日历 | {code} | {trade_date}"]

    try:
        history_data = _eastmoney_datacenter(
            "RPT_LIFT_STAGE",
            filter_str=f"(SECURITY_CODE=\"{code}\")",
            page_size=15,
            sort_columns="FREE_DATE",
            sort_types="-1",
        )
        if history_data:
            lines.append(f"\n## 个股解禁记录 (共 {len(history_data)} 批)")
            lines.append("解禁时间 | 类型 | 解禁数量 | 占比")
            for row in history_data:
                lines.append(
                    f"  {str(row.get('FREE_DATE', ''))[:10]} "
                    f"| {row.get('LIMITED_STOCK_TYPE', '')} "
                    f"| {row.get('FREE_SHARES_NUM', '')} "
                    f"| {row.get('FREE_RATIO', '')}"
                )
        else:
            lines.append("\n无历史解禁记录。")
    except Exception as e:
        lines.append(f"个股解禁查询失败: {e}")

    try:
        end_dt = datetime.strptime(trade_date, "%Y-%m-%d") + pd.Timedelta(
            days=forward_days
        )
        end_str = end_dt.strftime("%Y-%m-%d")
        upcoming_data = _eastmoney_datacenter(
            "RPT_LIFT_STAGE",
            filter_str=(
                f"(SECURITY_CODE=\"{code}\")"
                f"(FREE_DATE>='{trade_date}')"
                f"(FREE_DATE<='{end_str}')"
            ),
            page_size=20,
            sort_columns="FREE_DATE",
            sort_types="1",
        )
        if upcoming_data:
            lines.append(f"\n## 未来 {forward_days} 天待解禁")
            for row in upcoming_data:
                lines.append(
                    f"  {str(row.get('FREE_DATE', ''))[:10]} "
                    f"| {row.get('LIMITED_STOCK_TYPE', '')} "
                    f"| 数量 {row.get('FREE_SHARES_NUM', '')} "
                    f"| 占比 {row.get('FREE_RATIO', '')}"
                )
        else:
            lines.append(f"\n未来 {forward_days} 天无待解禁。")
    except Exception as e:
        lines.append(f"解禁日历查询失败: {e}")

    return "\n".join(lines)


def get_industry_comparison(
    ticker: str,
    trade_date: str,
    top_n: int = 20,
) -> str:
    """Get industry sector performance comparison."""
    code = normalize_ticker(ticker)
    lines = [f"# 行业横向对比 | {code} | {trade_date}"]

    try:
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        params = {
            "pn": "1",
            "pz": "100",
            "po": "1",
            "np": "1",
            "fltt": "2",
            "invt": "2",
            "fs": "m:90+t:2",
            "fields": "f2,f3,f4,f12,f13,f14,f104,f105,f128,f136,f140,f141,f207",
        }
        r = _em_get(url, params=params, timeout=15)
        d = r.json()
        items = d.get("data", {}).get("diff", [])

        if items:
            lines.append(f"\n## 全行业表现 (东财 {len(items)} 个行业)")
            lines.append("排名 | 行业 | 涨跌幅 | 上涨 | 下跌 | 领涨股")
            for i, item in enumerate(items):
                name = item.get("f14", "")
                change_pct = item.get("f3", 0)
                up_count = item.get("f104", 0)
                down_count = item.get("f105", 0)
                leader = item.get("f140", "")
                lines.append(
                    f"  {i+1}. {name} "
                    f"| {change_pct}% "
                    f"| {up_count} "
                    f"| {down_count} "
                    f"| {leader}"
                )
                if i >= top_n * 2 - 1:
                    lines.append(f"  ... (showing top/bottom {top_n})")
                    break
        else:
            lines.append("行业数据获取为空。")
    except Exception as e:
        lines.append(f"行业对比查询失败: {e}")

    return "\n".join(lines)


def get_indicators(
    ticker: Annotated[str, "A-stock code"],
    indicator: Annotated[str, "Indicator name: macd/macds/macdh/rsi/boll/boll_ub/boll_lb"],
    curr_date: Annotated[str, "Current date YYYY-MM-DD"],
    look_back_days: Annotated[int, "Days to look back"] = 30,
) -> str:
    """Get a specific technical indicator from mootdx."""
    from .mootdx_client import mootdx_call

    code = normalize_ticker(ticker)
    logger.info("Fetching indicator %s for %s (look_back=%d)", indicator, code, look_back_days)

    try:
        result = mootdx_call(
            "indicators",
            symbol=code,
            indicator=indicator,
        )
        if result is None or (hasattr(result, "empty") and result.empty):
            return f"No {indicator} data available for {code}"

        if hasattr(result, "to_string"):
            return result.to_string()
        return str(result)

    except Exception as e:
        logger.warning("mootdx indicator failed for %s: %s", code, e)
        return f"Error fetching {indicator} for {code}: {str(e)}"


def get_fundamentals(
    ticker: Annotated[str, "A-stock code"],
    curr_date: Annotated[str, "Current date YYYY-MM-DD"],
    include_history: Annotated[bool, "Include historical data"] = True,
) -> str:
    """Get fundamental data for an A-stock from Tencent Finance."""
    code = normalize_ticker(ticker)
    from .tencent_quote import _tencent_quote

    try:
        quotes = _tencent_quote([code])
        if code not in quotes:
            return f"No fundamental data available for {code}"

        q = quotes[code]
        lines = [
            f"# Fundamental Data for {code} ({q.get('name', 'N/A')})",
            f"# Source: Tencent Finance",
            f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            f"Price: {q.get('price', 'N/A')}",
            f"P/E (TTM): {q.get('pe_ttm', 'N/A')}",
            f"P/E (Static): {q.get('pe_static', 'N/A')}",
            f"P/B: {q.get('pb', 'N/A')}",
            f"Market Cap: {q.get('mcap_yi', 'N/A')} 亿",
            f"Float Market Cap: {q.get('float_mcap_yi', 'N/A')} 亿",
            f"Turnover: {q.get('turnover_pct', 'N/A')}%",
            f"Limit Up: {q.get('limit_up', 'N/A')}",
            f"Limit Down: {q.get('limit_down', 'N/A')}",
        ]
        return "\n".join(lines)

    except Exception as e:
        return f"Error fetching fundamentals for {code}: {str(e)}"


def get_global_news(
    curr_date: Annotated[str, "Current date yyyy-mm-dd"],
    look_back_days: Annotated[int, "Days to look back"] = 7,
    limit: Annotated[int, "Max articles"] = 10,
) -> str:
    """Get China/global financial news via direct HTTP (CLS + Eastmoney)."""
    import uuid
    from dateutil.relativedelta import relativedelta

    start_dt = datetime.strptime(curr_date, "%Y-%m-%d") - relativedelta(
        days=look_back_days
    )
    start_date = start_dt.strftime("%Y-%m-%d")

    all_news: list[dict] = []

    # Source 1: CLS wire (财联社快讯)
    try:
        cls_url = "https://www.cls.cn/nodeapi/telegraphList"
        cls_params = {"rn": str(limit), "page": "1"}
        cls_headers = {"User-Agent": _UA, "Referer": "https://www.cls.cn/"}
        r_cls = default_client.get(cls_url, params=cls_params, headers=cls_headers, timeout=10)
        d_cls = r_cls.json()
        for item in d_cls.get("data", {}).get("roll_data", []):
            title = item.get("title", "") or item.get("brief", "")
            content = item.get("content", "") or item.get("brief", "")
            ctime = item.get("ctime", "")
            pub_time = ""
            if ctime:
                try:
                    pub_time = datetime.fromtimestamp(int(ctime)).strftime("%Y-%m-%d %H:%M")
                except (ValueError, TypeError, OSError):
                    pub_time = str(ctime)
            all_news.append({
                "title": title,
                "content": content,
                "time": pub_time,
                "source": "CLS Wire",
            })
    except Exception as e:
        logger.warning("CLS news fetch failed: %s", e)

    # Source 2: Eastmoney global (东财7x24资讯)
    try:
        em_url = "https://np-weblist.eastmoney.com/comm/web/getFastNewsList"
        em_params = {
            "client": "web",
            "biz": "web_724",
            "fastColumn": "102",
            "sortEnd": "",
            "pageSize": str(limit),
            "req_trace": str(uuid.uuid4()),
        }
        em_headers = {"User-Agent": _UA, "Referer": "https://kuaixun.eastmoney.com/"}
        r_em = _em_get(em_url, params=em_params, headers=em_headers, timeout=10)
        d_em = r_em.json()
        for item in d_em.get("data", {}).get("fastNewsList", []):
            title = item.get("title", "")
            summary = item.get("summary", "")[:200]
            pub_time = item.get("showTime", "")
            all_news.append({
                "title": title,
                "content": summary,
                "time": pub_time,
                "source": "Eastmoney Global",
            })
    except Exception as e:
        logger.warning("Eastmoney global news fetch failed: %s", e)

    if not all_news:
        return f"No global news found for {curr_date}"

    seen: set[str] = set()
    unique: list[dict] = []
    for n in all_news:
        if n["title"] not in seen:
            seen.add(n["title"])
            unique.append(n)

    news_str = ""
    for n in unique[:limit]:
        news_str += f"### {n['title']} (source: {n['source']})\n"
        if n.get("content"):
            snippet = (
                n["content"][:300] + "..."
                if len(n["content"]) > 300
                else n["content"]
            )
            news_str += f"{snippet}\n"
        news_str += "\n"

    return (
        f"## China & Global Market News, from {start_date} to {curr_date}:\n\n"
        + news_str
    )


def get_seat_activity_analysis(
    curr_date: Annotated[str, "Current date yyyy-mm-dd"] = "",
    period: Annotated[str, "Period: 1个月/3个月/6个月/一年"] = "1个月",
) -> str:
    """席位活跃度分析 — 龙虎榜营业部排行。

    使用买方/卖方明细报表聚合（RPT_BILLBOARD_DAILYDETAILSBUY/SELL）。
    """
    from datetime import timedelta as _td

    lines = ["# 席位活跃度分析"]
    lines.append(f"\n周期: {period}")

    if curr_date:
        end_dt = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        end_dt = datetime.now()

    period_days = {"1个月": 30, "3个月": 90, "6个月": 180, "一年": 365}
    days = period_days.get(period, 30)
    start_dt = end_dt - _td(days=days)

    seat_map: dict[str, dict] = {}

    # 批量查询（单页 Top 500，覆盖最活跃席位）
    for report, side in [
        ("RPT_BILLBOARD_DAILYDETAILSBUY", "buy"),
        ("RPT_BILLBOARD_DAILYDETAILSSELL", "sell"),
    ]:
        try:
            all_data = _eastmoney_datacenter(
                report,
                filter_str=f"(TRADE_DATE>='{start_dt.strftime('%Y-%m-%d')}')(TRADE_DATE<='{end_dt.strftime('%Y-%m-%d')}')",
                page_size=500,
                sort_columns="BUY" if side == "buy" else "SELL",
                sort_types="-1",
            )
            for row in all_data:
                name = str(row.get("OPERATEDEPT_NAME", "")).strip()
                if not name:
                    continue
                amt = float(row.get("BUY") if side == "buy" else row.get("SELL") or 0)
                if name not in seat_map:
                    seat_map[name] = {"buy": 0, "sell": 0, "appear": set()}
                seat_map[name][side] += amt
                trade_date = str(row.get("TRADE_DATE", ""))[:10]
                if trade_date:
                    seat_map[name]["appear"].add(trade_date)
        except Exception:
            pass

    if not seat_map:
        lines.append(f"\n{period}内无龙虎榜席位数据。")
        return "\n".join(lines)

    sorted_seats = sorted(
        seat_map.items(),
        key=lambda x: x[1]["buy"] + x[1]["sell"],
        reverse=True,
    )

    lines.append(f"\n共 {len(sorted_seats)} 个营业部")
    lines.append(
        "序号 | 营业部名称 | 龙虎榜成交额(万) | 上榜次数 | "
        "买入额(万) | 卖出额(万) | 净买入额(万)"
    )

    for idx, (name, stats) in enumerate(sorted_seats[:30], 1):
        buy_wan = round(stats["buy"] / 10000, 2)
        sell_wan = round(stats["sell"] / 10000, 2)
        turnover_wan = round(buy_wan + sell_wan, 2)
        net_buy_wan = round(buy_wan - sell_wan, 2)
        appear_count = len(stats["appear"])
        lines.append(
            f"  {idx} | {name} | {turnover_wan} | {appear_count} | "
            f"{buy_wan} | {sell_wan} | {net_buy_wan}"
        )

    return "\n".join(lines)


def get_stock_activity_analysis(
    curr_date: Annotated[str, "Current date yyyy-mm-dd"] = "",
    period: Annotated[str, "Period: 1个月/3个月/6个月/一年"] = "1个月",
) -> str:
    """股票活跃度分析 — 个股龙虎榜上榜频次排行。"""
    from datetime import timedelta as _td

    lines = ["# 股票活跃度分析"]
    lines.append(f"\n周期: {period}")

    if curr_date:
        end_dt = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        end_dt = datetime.now()

    period_days = {"1个月": 30, "3个月": 90, "6个月": 180, "一年": 365}
    days = period_days.get(period, 30)
    start_dt = end_dt - _td(days=days)
    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")

    lines.append(f"日期范围: {start_str} ~ {end_str}")

    try:
        data = _eastmoney_datacenter(
            "RPT_DAILYBILLBOARD_DETAILSNEW",
            filter_str=f"(TRADE_DATE>='{start_str}')(TRADE_DATE<='{end_str}')",
            page_size=500,
            sort_columns="BILLBOARD_DEAL_AMT",
            sort_types="-1",
        )
    except Exception as e:
        return f"股票活跃度查询失败: {e}"

    if not data:
        lines.append(f"\n{period}内无龙虎榜数据。")
        return "\n".join(lines)

    stock_map: dict[str, dict] = {}
    for row in data:
        code = str(row.get("SECURITY_CODE", ""))
        name = str(row.get("SECURITY_NAME_ABBR", ""))
        if code not in stock_map:
            stock_map[code] = {"name": name, "turnover": 0, "appear": set(), "last_date": ""}
        stock_map[code]["turnover"] += float(row.get("BILLBOARD_DEAL_AMT") or 0)
        trade_date = str(row.get("TRADE_DATE", ""))[:10]
        stock_map[code]["appear"].add(trade_date)
        if trade_date > stock_map[code]["last_date"]:
            stock_map[code]["last_date"] = trade_date

    sorted_stocks = sorted(
        stock_map.items(),
        key=lambda x: x[1]["turnover"],
        reverse=True,
    )

    lines.append(f"\n共 {len(sorted_stocks)} 只股票")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 最近上榜日 | 龙虎榜成交额(万) | 上榜次数"
    )

    for idx, (code, stats) in enumerate(sorted_stocks[:30], 1):
        turnover_wan = round(stats["turnover"] / 10000, 2)
        appear_count = len(stats["appear"])
        lines.append(
            f"  {idx} | {code} | {stats['name']} | {stats['last_date']} | "
            f"{turnover_wan} | {appear_count}"
        )

    return "\n".join(lines)
