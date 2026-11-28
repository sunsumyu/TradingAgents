"""融资融券数据中心 — 个股明细 + 市场统计 + 板块（行业/概念）分布。

Data source:
    * akshare（上交所 / 深交所融资融券数据）— 个股明细 / 市场统计
    * 东财 datacenter-web ``RPTA_WEB_BKJYMXN`` — 行业/概念板块两融分布

Functions:
    get_margin_detail()          — 融资融券个股明细排行
    get_margin_market_stat()     — 融资融券市场统计（时间序列）
    get_margin_industry()        — 融资融券行业/概念分布（东财板块两融报表）
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from .eastmoney import _eastmoney_datacenter_all_pages

logger = logging.getLogger(__name__)

# 东财板块两融报表（2026-09-29 实测核实）：按「交易日 × 板块」一行，
# BOARD_TYPE ∈ {财富通行业, 财富通概念, 财富通地域}。
_BKJYMXN_REPORT = "RPTA_WEB_BKJYMXN"


def _safe_akshare_call(fn_name: str, **kwargs) -> Any:
    """Lazy-import akshare and call a function, returning None on failure."""
    try:
        import akshare as ak
        fn = getattr(ak, fn_name)
        return fn(**kwargs)
    except ImportError:
        logger.warning("akshare not installed; %s unavailable", fn_name)
        return None
    except Exception as e:
        logger.warning("akshare.%s failed: %s", fn_name, e)
        return None


def _format_yi(val: float | None) -> str:
    """Format a value in 亿元 (100M yuan)."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "--"
    return f"{val / 1e8:.2f}亿"


def _format_wan(val: float | None) -> str:
    """Format a value in 万元 (10K yuan)."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "--"
    return f"{val / 1e4:.2f}万"


def build_margin_detail_data(
    df: pd.DataFrame | None,
    market_label: str,
    total_count: int,
) -> dict[str, Any]:
    """Pure domain mapper: convert raw DataFrame into structured margin detail dict."""
    if df is None or df.empty:
        return {"items": [], "total": 0, "market": market_label}
    items = []
    for _, row in df.iterrows():
        code = str(row.get("code", ""))
        name = str(row.get("name", ""))
        balance = float(row.get("margin_balance", 0) or 0)
        buy = float(row.get("margin_buy", 0) or 0)
        repay = float(row.get("margin_repay", 0) or 0)
        net_buy = buy - repay
        short_qty = float(row.get("short_qty", 0) or 0)
        short_sell = float(row.get("short_sell", 0) or 0)
        short_repay = float(row.get("short_repay", 0) or 0)
        net_short = short_sell - short_repay
        items.append({
            "code": code,
            "name": name,
            "margin_balance": balance,
            "margin_buy": buy,
            "margin_repay": repay,
            "net_buy": net_buy,
            "short_qty": short_qty,
            "short_sell": short_sell,
            "short_repay": short_repay,
            "net_short": net_short,
        })
    return {"items": items, "total": total_count, "market": market_label}


def format_margin_detail_markdown(data: dict[str, Any], date_str: str) -> str:
    """Presentation adapter: render structured margin detail dict to markdown."""
    lines = ["# 融资融券明细"]
    market_label = data.get("market", "")
    lines.append(f"\n市场: {market_label}")
    lines.append(f"日期: {date_str}")
    items = data.get("items", [])
    if not items:
        lines.append(f"\n{market_label}近5日无融资融券明细数据。")
        return "\n".join(lines)
    lines.append(f"\n共 {data.get('total', len(items))} 只标的，展示前 {len(items)}")
    lines.append(
        "序号 | 证券代码 | 证券简称 | 融资余额(亿) | 融资买入(亿) | 融资偿还(亿) | "
        "净买入(亿) | 融券余量 | 融券卖出 | 融券偿还 | 净卖出"
    )
    for idx, item in enumerate(items, 1):
        lines.append(
            f"  {idx} | {item['code']} | {item['name']} | "
            f"{_format_yi(item['margin_balance'])} | {_format_yi(item['margin_buy'])} | {_format_yi(item['margin_repay'])} | "
            f"{_format_yi(item['net_buy'])} | "
            f"{_format_wan(item['short_qty'])} | {_format_wan(item['short_sell'])} | {_format_wan(item['short_repay'])} | {_format_wan(item['net_short'])}"
        )
    return "\n".join(lines)


def get_margin_detail_structured(
    market: str = "sh", curr_date: str = ""
) -> tuple[dict[str, Any], str]:
    """Dual-track entry for 融资融券明细: returns (structured_data, markdown)."""
    market_map = {"sh": "沪市", "sz": "深市", "bj": "北交所"}
    market_label = market_map.get(market, market)

    if curr_date:
        ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()
    date_display = curr_date or ref_date.strftime("%Y-%m-%d")

    df = None
    for i in range(6):
        try_date = (ref_date - timedelta(days=i)).strftime("%Y%m%d")
        if market == "sh":
            df = _safe_akshare_call("stock_margin_detail_sse", date=try_date)
        elif market == "sz":
            df = _safe_akshare_call("stock_margin_detail_szse", date=try_date)
        elif market == "bj":
            df = _safe_akshare_call("stock_margin_detail_bse", date=try_date)
        else:
            err_data = {"items": [], "total": 0, "market": market_label}
            return err_data, f"# 融资融券明细\n\n市场: {market_label}\n日期: {date_display}\n\n不支持的市场: {market}"
        if df is not None and not df.empty:
            break

    if df is None or df.empty:
        empty_data = {"items": [], "total": 0, "market": market_label}
        return empty_data, format_margin_detail_markdown(empty_data, date_display)

    col_map = {}
    for col in df.columns:
        if "代码" in col:
            col_map[col] = "code"
        elif "简称" in col:
            col_map[col] = "name"
        elif "融资余额" in col:
            col_map[col] = "margin_balance"
        elif "融资买入" in col:
            col_map[col] = "margin_buy"
        elif "融资偿还" in col:
            col_map[col] = "margin_repay"
        elif "融券余量" in col:
            col_map[col] = "short_qty"
        elif "融券卖出" in col:
            col_map[col] = "short_sell"
        elif "融券偿还" in col:
            col_map[col] = "short_repay"

    if col_map:
        df = df.rename(columns=col_map)

    if "margin_balance" in df.columns:
        df = df.sort_values("margin_balance", ascending=False)
    df_top = df.head(50)

    structured = build_margin_detail_data(df_top, market_label, len(df))
    md = format_margin_detail_markdown(structured, date_display)
    return structured, md


def get_margin_detail(market: str = "sh", curr_date: str = "") -> str:
    """融资融券个股明细排行（向后兼容入口，返回 Markdown 字符串）。"""
    _, md = get_margin_detail_structured(market=market, curr_date=curr_date)
    return md


def build_margin_market_stat_data(df_agg: pd.DataFrame | None) -> dict[str, Any]:
    """Pure domain mapper: convert aggregated DataFrame to structured market stat dict."""
    if df_agg is None or df_agg.empty:
        return {"items": [], "total": 0}
    items = []
    for _, row in df_agg.iterrows():
        date_str = str(row.get("date", ""))
        if len(date_str) == 8:
            date_str = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
        items.append({
            "date": date_str,
            "margin_balance": float(row.get("margin_balance", 0) or 0),
            "margin_buy": float(row.get("margin_buy", 0) or 0),
            "short_qty": float(row.get("short_qty", 0) or 0),
            "short_balance": float(row.get("short_balance", 0) or 0),
            "total_balance": float(row.get("total_balance", 0) or 0),
        })
    return {"items": items, "total": len(items)}


def format_margin_market_stat_markdown(data: dict[str, Any], market_label: str) -> str:
    """Presentation adapter: render structured market stat dict to markdown."""
    lines = ["# 融资融券市场统计"]
    lines.append(f"\n市场: {market_label}")
    items = data.get("items", [])
    if not items:
        lines.append("\n无有效数据。")
        return "\n".join(lines)
    lines.append(f"\n近 {len(items)} 个交易日")
    lines.append(
        "日期 | 融资余额(亿) | 融资买入(亿) | 融券余量(万) | "
        "融券余量金额(亿) | 融资融券余额(亿)"
    )
    for item in items:
        lines.append(
            f"  {item['date']} | "
            f"{_format_yi(item['margin_balance'])} | "
            f"{_format_yi(item['margin_buy'])} | "
            f"{int(item['short_qty']):,} | "
            f"{_format_yi(item['short_balance'])} | "
            f"{_format_yi(item['total_balance'])}"
        )
    return "\n".join(lines)


def get_margin_market_stat_structured(
    market: str = "total", curr_date: str = ""
) -> tuple[dict[str, Any], str]:
    """Dual-track entry for 融资融券市场统计: returns (structured_data, markdown)."""
    market_map = {"total": "全市场", "sh": "沪市", "sz": "深市"}
    market_label = market_map.get(market, market)

    if curr_date:
        ref_date = datetime.strptime(curr_date, "%Y-%m-%d")
    else:
        ref_date = datetime.now()

    start_date = (ref_date - timedelta(days=90)).strftime("%Y%m%d")
    end_date = ref_date.strftime("%Y%m%d")

    if market in ("total", "sh"):
        df_sh = _safe_akshare_call(
            "stock_margin_sse", start_date=start_date, end_date=end_date
        )
    else:
        df_sh = None

    if market in ("total", "sz"):
        try:
            import akshare as ak
            df_sz = ak.stock_margin_szse(start_date=start_date, end_date=end_date)
        except Exception as e:
            logger.warning("stock_margin_szse failed: %s", e)
            df_sz = None
    else:
        df_sz = None

    if df_sh is None and df_sz is None:
        empty_data = {"items": [], "total": 0}
        return empty_data, f"# 融资融券市场统计\n\n市场: {market_label}\n\n近期无融资融券市场统计数据。"

    all_rows: list[dict] = []
    if df_sh is not None and not df_sh.empty:
        for _, row in df_sh.iterrows():
            all_rows.append({
                "date": str(row.get("信用交易日期", "")),
                "market": "sh",
                "margin_balance": float(row.get("融资余额", 0) or 0),
                "margin_buy": float(row.get("融资买入额", 0) or 0),
                "short_qty": float(row.get("融券余量", 0) or 0),
                "short_balance": float(row.get("融券余量金额", 0) or 0),
                "total_balance": float(row.get("融资融券余额", 0) or 0),
            })

    if df_sz is not None and not df_sz.empty:
        for _, row in df_sz.iterrows():
            all_rows.append({
                "date": str(row.get("信用交易日期", "")),
                "market": "sz",
                "margin_balance": float(row.get("融资余额", 0) or 0),
                "margin_buy": float(row.get("融资买入额", 0) or 0),
                "short_qty": float(row.get("融券余量", 0) or 0),
                "short_balance": float(row.get("融券余额", 0) or 0),
                "total_balance": float(row.get("融资融券余额", 0) or 0),
            })

    if not all_rows:
        empty_data = {"items": [], "total": 0}
        return empty_data, format_margin_market_stat_markdown(empty_data, market_label)

    df_all = pd.DataFrame(all_rows)
    if market == "total":
        df_agg = df_all.groupby("date").sum(numeric_only=True).reset_index()
    else:
        df_agg = df_all[df_all["market"] == market].drop(columns=["market"])

    df_agg = df_agg.sort_values("date").tail(30)
    structured = build_margin_market_stat_data(df_agg)
    md = format_margin_market_stat_markdown(structured, market_label)
    return structured, md


def get_margin_market_stat(market: str = "total", curr_date: str = "") -> str:
    """融资融券市场统计（向后兼容入口，返回 Markdown 字符串）。"""
    _, md = get_margin_market_stat_structured(market=market, curr_date=curr_date)
    return md


def build_margin_industry_data(
    top_rows: list[dict[str, Any]],
    board_type_label: str,
    latest_date: str,
    total_count: int,
    total_fin: float,
) -> dict[str, Any]:
    """Pure domain mapper: convert raw eastmoney report rows to structured margin industry dict."""
    def _to_float(v: Any) -> float:
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    items = []
    for r in top_rows:
        fin = _to_float(r.get("FIN_BALANCE"))
        loan = _to_float(r.get("LOAN_BALANCE"))
        margin = _to_float(r.get("MARGIN_BALANCE"))
        ratio = _to_float(r.get("FIN_BALANCE_RATIO"))
        name = str(r.get("BOARD_NAME", "-"))
        items.append({
            "board_code": "",
            "industry": name,
            "name": name,
            "margin_balance": fin,
            "margin_ratio_pct": round(fin / total_fin * 100, 2) if total_fin else 0.0,
            "short_balance": loan,
            "total_balance": margin,
            "market_cap_ratio_pct": ratio,
        })
    return {
        "items": items,
        "board_type": board_type_label,
        "date": latest_date,
        "total": total_count,
    }


def format_margin_industry_markdown(
    data: dict[str, Any],
    report_name: str,
    latest_date: str,
    day_count: int,
    label: str,
) -> str:
    """Presentation adapter: render structured margin industry dict to markdown."""
    items = data.get("items", [])
    if not items:
        return (
            f"# 融资融券{label}分布 | 暂无数据\n\n"
            f"⚠️ 东财 {report_name} 暂无数据"
            "（可能为非交易日或接口 9701 繁忙，可稍后重试）。"
        )
    lines = [
        f"# 融资融券{label}分布 | {latest_date}",
        f"# Source: 东财 datacenter {report_name}",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"# 共 {day_count} 个{label}板块（按融资余额降序，展示前 {len(items)}）",
        "",
        "板块 | 融资余额(亿) | 融资余额占比% | 融券余额(亿) | 两融余额(亿) | 占流通市值比%",
    ]
    for item in items:
        lines.append(
            " | ".join([
                item["name"],
                f"{item['margin_balance'] / 1e8:.2f}",
                f"{item['margin_ratio_pct']:.2f}",
                f"{item['short_balance'] / 1e8:.2f}",
                f"{item['total_balance'] / 1e8:.2f}",
                f"{item['market_cap_ratio_pct']:.2f}",
            ])
        )
    return "\n".join(lines)


def get_margin_industry_structured(
    curr_date: str = "",
    board_type: str = "industry",
    page_size: int = 200,
) -> tuple[dict[str, Any], str]:
    """Dual-track entry for 融资融券板块分布: returns (structured_data, markdown)."""
    want = "财富通行业" if board_type == "industry" else "财富通概念"
    label = "行业" if board_type == "industry" else "概念"
    filter_str = f"(TRADE_DATE<='{curr_date}')" if curr_date else ""
    try:
        rows = _eastmoney_datacenter_all_pages(
            _BKJYMXN_REPORT,
            filter_str=filter_str,
            page_size=500,
            sort_columns="TRADE_DATE",
            sort_types="-1",
            max_pages=4,
        )
    except Exception as e:  # noqa: BLE001 — network/parse failure degrades to a notice
        logger.warning("RPTA_WEB_BKJYMXN fetch failed: %s", e)
        rows = []

    if not rows:
        when = f"≤ {curr_date}" if curr_date else "最新"
        empty_data = {"items": [], "board_type": label, "date": curr_date, "total": 0}
        md = (
            f"# 融资融券{label}分布 | 暂无数据\n\n"
            f"⚠️ 东财 {_BKJYMXN_REPORT} 在 {when} 交易日无数据"
            "（可能为非交易日或接口 9701 繁忙，可稍后重试）。"
        )
        return empty_data, md

    latest = max(str(r.get("TRADE_DATE", ""))[:10] for r in rows)
    day_rows = [
        r
        for r in rows
        if str(r.get("TRADE_DATE", ""))[:10] == latest and r.get("BOARD_TYPE") == want
    ]

    def _to_float(v: Any) -> float:
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    day_rows.sort(key=lambda r: _to_float(r.get("FIN_BALANCE")), reverse=True)
    total_fin = sum(_to_float(r.get("FIN_BALANCE")) for r in day_rows) or 1.0
    top = day_rows[: max(1, page_size)]

    structured = build_margin_industry_data(
        top_rows=top,
        board_type_label=label,
        latest_date=latest,
        total_count=len(day_rows),
        total_fin=total_fin,
    )
    md = format_margin_industry_markdown(
        data=structured,
        report_name=_BKJYMXN_REPORT,
        latest_date=latest,
        day_count=len(day_rows),
        label=label,
    )
    return structured, md


def get_margin_industry(
    curr_date: str = "",
    board_type: str = "industry",
    page_size: int = 200,
) -> str:
    """融资融券板块分布（向后兼容入口，返回 Markdown 字符串）。"""
    _, md = get_margin_industry_structured(
        curr_date=curr_date, board_type=board_type, page_size=page_size
    )
    return md
