"""沪深港通（Phase 17.11）— 东财数据中心 hsgt / hsgtcg 域。

数据源（东财数据中心·沪深港通，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  - ``reportName=RPT_MUTUAL_DEAL_HISTORY``（沪深港通**成交历史**，每通道每日一行）
  - ``reportName=RPT_MUTUAL_TOP10DEAL``（沪深港通**十大成交股**，每通道每日 10 行）
  - ``reportName=RPT_NORTH_NETBUY``（**北向资金净买额**，日/周/月/季/年序列）

通道编码 ``MUTUAL_TYPE``（页 JS ``mapping`` + akshare ``stock_hsgt_hist_em`` 双证）：

======  ===========  ==================================================
编码    通道         说明
======  ===========  ==================================================
001     沪股通        北向·上海
003     深股通        北向·深圳
002     港股通(沪)    南向·香港（经上海）
004     港股通(深)    南向·香港（经深圳）
005     北向资金      001+003 汇总（仅成交历史有）
006     南向资金      002+004 汇总（仅成交历史有）
======  ===========  ==================================================

北向资金净买额 ``DATE_TYPE_CODE``：001 日 / 002 周 / 003 月 / 004 季 / 005 年。

**量纲核验（本工单核心，2026-10-02 三重互证）：**

* ``RPT_MUTUAL_DEAL_HISTORY`` 金额字段（``NET_DEAL_AMT``/``BUY_AMT``/``SELL_AMT``/
  ``ACCUM_DEAL_AMT``/``FUND_INFLOW``/``DEAL_AMT``）单位为**百万元**（页 JS
  ``{zoom: 6, fix: '元'}`` → 值 ×1e6 = 元 ⇒ 源值 ×1e6 元 = ÷100 亿元）。
  互证：2024-08-16 沪股通 ``NET_DEAL_AMT=-2568.22`` ÷100 = **-25.68 亿元**，与
  ``RPT_NORTH_NETBUY`` 同日 ``HNETBUY=-25.68``（亿元）完全一致；深股通 -42.07 同理，
  两者合计 -67.75 = ``NETBUY``。历史累计亦互证：001 累计 10081.21 + 003 累计 7534.02 =
  17615.23 亿元 = ``RPT_NORTH_ACCUM_NETBUY.ACCUM_NETBUY_AMT``。
* ``HOLD_MARKET_CAP`` 单位为**元**（÷1e8 → 亿元）；``INDEX_CLOSE_PRICE`` 元。
* ``LS_CHANGE_RATE``/``INDEX_CHANGE_RATE`` **已是百分数**（9.99 / 0.31）。
* ``RPT_NORTH_NETBUY`` 的 ``NETBUY``/``HNETBUY``/``SNETBUY`` **已是亿元**（无需换算）。
* ``RPT_MUTUAL_TOP10DEAL`` 金额字段（``NET_BUY_AMT``/``BUY_AMT``/``SELL_AMT``/
  ``DEAL_AMT``/``DEAL_AMOUNT``）单位为**元**（÷1e8 → 亿元）；``CHANGE_RATE``/
  ``MUTUAL_RATIO``/``TURNOVERRATE`` **已是百分数**（页 JS ``{fix: '%', num: 2}``，
  药明康德 +4.16% 与千股千评同日同值互证）。

**注意：** 与 ``RPT_INDEX_TS_COMPONENT``（成分股，``CHANGE_RATE`` 为小数）不同，
本域涨跌幅**已是百分数**，不再 ×100。

三种视图（``view`` 参数）：

* ``history``（默认）— 成交历史，``channel`` ∈ north/hgt/sgt/south/ggth/ggts。
* ``top10`` — 十大成交股，``channel`` ∈ hgt/sgt/ggth/ggts，默认最新交易日。
* ``netbuy`` — 北向资金净买额，``period`` ∈ d/w/m/q/y。

日频/报告期频率 → TTL 默认。``pageSize`` 服务端上限 500/页，本模块自动分页。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_DEAL_HISTORY = "RPT_MUTUAL_DEAL_HISTORY"
_TOP10 = "RPT_MUTUAL_TOP10DEAL"
_NORTH_NETBUY = "RPT_NORTH_NETBUY"

# 成交历史通道：key → (MUTUAL_TYPE, 显示名)
_CHANNELS: dict[str, tuple[str, str]] = {
    "north": ("005", "北向资金"),
    "hgt": ("001", "沪股通"),
    "sgt": ("003", "深股通"),
    "south": ("006", "南向资金"),
    "ggth": ("002", "港股通(沪)"),
    "ggts": ("004", "港股通(深)"),
}
_DEFAULT_CHANNEL = "north"

# 十大成交股通道（无汇总口径）
_TOP10_CHANNELS: dict[str, tuple[str, str]] = {
    "hgt": ("001", "沪股通"),
    "sgt": ("003", "深股通"),
    "ggth": ("002", "港股通(沪)"),
    "ggts": ("004", "港股通(深)"),
}
_DEFAULT_TOP10_CHANNEL = "hgt"

# 北向资金净买额周期：key → (DATE_TYPE_CODE, 显示名)
_NORTH_PERIODS: dict[str, tuple[str, str]] = {
    "d": ("001", "日"),
    "w": ("002", "周"),
    "m": ("003", "月"),
    "q": ("004", "季"),
    "y": ("005", "年"),
}
_DEFAULT_PERIOD = "d"

_HEADER_HISTORY = (
    "日期 | 当日成交净买额(亿元) | 买入成交额(亿元) | 卖出成交额(亿元) | "
    "历史累计净买额(亿元) | 成交金额(亿元) | 领涨股 | 领涨股涨跌幅(%) | "
    "指数收盘 | 指数涨跌幅(%) | 持股市值(亿元)"
)
_HEADER_TOP10 = (
    "排名 | 代码 | 简称 | 收盘价 | 涨跌幅(%) | 净买额(亿元) | 买入金额(亿元) | "
    "卖出金额(亿元) | 成交金额(亿元) | 占成交比(%) | 换手率(%)"
)
_HEADER_NETBUY = "日期 | 净买额(亿元) | 沪股通净买额(亿元) | 深股通净买额(亿元) | 沪深300"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, scale: float = 1.0, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n * scale:.{dp}f}"


def _txt(v) -> str:
    t = str(v).strip() if v not in (None, "") else ""
    return t or "-"


def _f_cap(v) -> str:
    """持股市值（元 → 亿元）；0/None 为汇总口径哨兵 → 「-」。"""
    n = _num(v)
    if not n:
        return "-"
    return f"{n * 1e-8:.2f}"


def _fetch(
    report: str,
    *,
    filter_str: str,
    columns: str,
    sort_col: str,
    sort_type: str,
    cap: int,
) -> list[dict]:
    """自动翻页拉取（服务端 500/页上限），最多 ``cap`` 行。"""
    rows: list[dict] = []
    per_page = min(500, max(1, cap))
    page = 1
    while len(rows) < cap:
        params = {
            "reportName": report,
            "columns": columns,
            "filter": filter_str,
            "pageNumber": page,
            "pageSize": per_page,
            "sortColumns": sort_col,
            "sortTypes": sort_type,
            "source": "WEB",
            "client": "WEB",
        }
        r = default_client.get(_URL, params=params, timeout=25)
        batch = ((r.json().get("result") or {}).get("data")) or []
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < per_page:
            break
        page += 1
    return rows[:cap]


def _head(title: str) -> list[str]:
    return [
        title,
        "# Source: 东财 datacenter (沪深港通)",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def _row_history(row: dict) -> str:
    return " | ".join([
        _d10(row.get("TRADE_DATE")),
        _f(row.get("NET_DEAL_AMT"), 0.01),          # 百万元 → 亿元
        _f(row.get("BUY_AMT"), 0.01),
        _f(row.get("SELL_AMT"), 0.01),
        _f(row.get("ACCUM_DEAL_AMT"), 0.01),
        _f(row.get("DEAL_AMT"), 0.01),
        _txt(row.get("LEAD_STOCKS_NAME")),
        _f(row.get("LS_CHANGE_RATE")),              # 已是百分数
        _f(row.get("INDEX_CLOSE_PRICE")),
        _f(row.get("INDEX_CHANGE_RATE")),           # 已是百分数
        _f_cap(row.get("HOLD_MARKET_CAP")),         # 元 → 亿元（0 哨兵归一「-」）
    ])


def get_hsgt_deal_history(channel: str = "north", page_size: int = 60) -> str:
    """沪深港通成交历史（东财 RPT_MUTUAL_DEAL_HISTORY）。

    Args:
        channel: north/hgt/sgt/south/ggth/ggts（默认 north 北向资金）。
        page_size: 最多返回交易日数（默认 60）。
    """
    key = str(channel or "").strip() or _DEFAULT_CHANNEL
    mt, name = _CHANNELS.get(key, _CHANNELS[_DEFAULT_CHANNEL])
    title = f"# 沪深港通成交历史 | {name}"
    cap = max(1, int(page_size))
    try:
        rows = _fetch(
            _DEAL_HISTORY,
            filter_str=f'(MUTUAL_TYPE="{mt}")',
            columns="ALL",
            sort_col="TRADE_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt deal history failed for %s: %s", key, exc)
        return "\n".join(_head(title) + ["⚠️ 沪深港通成交历史接口不可用。"])

    if rows:
        title = f"{title} | {_d10(rows[0].get('TRADE_DATE'))}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_HISTORY)
    lines.extend(_row_history(r) for r in rows)
    return "\n".join(lines)


def _row_top10(row: dict) -> str:
    return " | ".join([
        _txt(row.get("RANK")),
        _txt(row.get("SECURITY_CODE")),
        _txt(row.get("SECURITY_NAME")),
        _f(row.get("CLOSE_PRICE")),
        _f(row.get("CHANGE_RATE")),                 # 已是百分数
        _f(row.get("NET_BUY_AMT"), 1e-8),           # 元 → 亿元
        _f(row.get("BUY_AMT"), 1e-8),
        _f(row.get("SELL_AMT"), 1e-8),
        _f(row.get("DEAL_AMT"), 1e-8),
        _f(row.get("MUTUAL_RATIO")),                # 已是百分数
        _f(row.get("TURNOVERRATE")),                # 已是百分数
    ])


def get_hsgt_top10(
    channel: str = "hgt", trade_date: str = "", page_size: int = 10
) -> str:
    """沪深港通十大成交股（东财 RPT_MUTUAL_TOP10DEAL）。

    Args:
        channel: hgt/sgt/ggth/ggts（默认 hgt 沪股通）。
        trade_date: 交易日 ``YYYY-MM-DD``；空 → 最新交易日。
        page_size: 最多返回条数（默认 10，即当日全榜）。
    """
    key = str(channel or "").strip() or _DEFAULT_TOP10_CHANNEL
    mt, name = _TOP10_CHANNELS.get(key, _TOP10_CHANNELS[_DEFAULT_TOP10_CHANNEL])
    title = f"# 沪深港通十大成交股 | {name}"
    cap = max(1, int(page_size))
    td = str(trade_date or "").strip()
    filter_str = f'(MUTUAL_TYPE="{mt}")'
    if td:
        filter_str += f"(TRADE_DATE='{td}')"
    try:
        rows = _fetch(
            _TOP10,
            filter_str=filter_str,
            columns="ALL",
            sort_col="TRADE_DATE,RANK",
            sort_type="-1,1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt top10 failed for %s: %s", key, exc)
        return "\n".join(_head(title) + ["⚠️ 沪深港通十大成交股接口不可用。"])

    if rows:
        title = f"{title} | {_d10(rows[0].get('TRADE_DATE'))}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_TOP10)
    lines.extend(_row_top10(r) for r in rows)
    return "\n".join(lines)


def _row_netbuy(row: dict) -> str:
    return " | ".join([
        _d10(row.get("TRADE_DATE")),
        _f(row.get("NETBUY")),          # 已是亿元
        _f(row.get("HNETBUY")),
        _f(row.get("SNETBUY")),
        _f(row.get("INDEX_PRICE")),
    ])


def get_hsgt_north_netbuy(period: str = "d", page_size: int = 60) -> str:
    """北向资金净买额序列（东财 RPT_NORTH_NETBUY）。

    Args:
        period: d/w/m/q/y（日/周/月/季/年，默认 d）。
        page_size: 最多返回期数（默认 60）。
    """
    key = str(period or "").strip() or _DEFAULT_PERIOD
    dtc, name = _NORTH_PERIODS.get(key, _NORTH_PERIODS[_DEFAULT_PERIOD])
    title = f"# 北向资金净买额 | {name}"
    cap = max(1, int(page_size))
    try:
        rows = _fetch(
            _NORTH_NETBUY,
            filter_str=f'(DATE_TYPE_CODE="{dtc}")',
            columns="ALL",
            sort_col="TRADE_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt north netbuy failed for %s: %s", key, exc)
        return "\n".join(_head(title) + ["⚠️ 北向资金净买额接口不可用。"])

    if rows:
        title = f"{title} | {_d10(rows[0].get('TRADE_DATE'))}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_NETBUY)
    lines.extend(_row_netbuy(r) for r in rows)
    return "\n".join(lines)
