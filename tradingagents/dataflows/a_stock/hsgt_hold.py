"""沪深港通持股（Phase 17.13）— 东财数据中心 hsgtcg 域（可用部分）。

数据源（东财数据中心·沪深港通持股，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  - ``reportName=RPT_MUTUAL_BOARD_HOLDRANK_NEW``（**北向持股板块排行**，每板块每报告期一行，
    ``BOARD_TYPE``：3 地域 / 4 概念 / 5 行业；报告期频，最新 2026-06-30）
  - ``reportName=RPT_MUTUAL_STOCK_HOLDRANKS``（**南向持股每日个股统计**，每通道每交易日一股一行，
    ``MUTUAL_TYPE``：002 港股通(沪) / 004 港股通(深)；日频）
  - ``reportName=RPT_MUTUAL_HOLDRANK_NEW``（**北向持股个股排行**，每股每报告期一行，
    ``MUTUAL_TYPE``：001 沪股通 / 003 深股通；季频，最新 2026-06-30）— Phase 17.14
  - ``reportName=RPT_NORTH_ORG_HOLDRANK_NEW``（**北向机构持股排行**，每机构每报告期一行，
    ``MUTUAL_TYPE``：005 北向合计（=001+003 数值互证）/ 001 / 003；季频）— Phase 17.14

**量纲核验（本工单核心，2026-10-02 数值互证）：**

* ``RPT_MUTUAL_BOARD_HOLDRANK_NEW``：``HOLD_SHARES``/``HOLD_SHARES_LAST`` 单位**股**；
  ``HOLD_MARKET_CAP``/``HOLD_MARKET_CAP_LAST``/``ADD_MARKET_CAP``/``BOARD_MARKET_CAP``/
  ``MAXHOLD_CAP`` 单位**元**；``ADD_SHARES_AMP``/``HOLD_SHARES_RATIO``/
  ``COMPOSITION_QUANTITY_RATIO``/``HOLD_BOARD_RATIO`` **已是百分数**——
  半导体 2026-06-30：``ADD_SHARES_AMP=129.296028633051`` =
  ``ADD_MARKET_CAP`` ÷ ``HOLD_MARKET_CAP_LAST`` × 100 = 255143270534.996 / 197332642953.1
  × 100 ✓；``HOLD_BOARD_RATIO=3.336188939984`` =
  ``HOLD_MARKET_CAP`` ÷ ``BOARD_MARKET_CAP`` × 100 ✓。
* ``RPT_MUTUAL_STOCK_HOLDRANKS``（南向·港股）：``HOLD_SHARES`` 单位**股**；
  ``HOLD_MARKET_CAP``/``ADD_MARKET_CAP`` 单位**港元**（腾讯控股 2026-09-30
  ``HOLD_SHARES=1079451366`` × ``CLOSE_PRICE=431`` = ``HOLD_MARKET_CAP=465243538746``，
  与源值逐位一致；``CLOSE_PRICE`` 为港元股价）；``HOLD_SHARES_RATIO``/``CHANGE_RATE``/
  ``ADD_SHARES_AMP`` **已是百分数**；``HOLD_SHARES_CHANGE`` 单位**股**（带符号）。
  每通道每交易日一股一行（663 只，无重复行，``RN`` 为行号非去重键，**不加 RN 过滤**）。

**量纲核验（Phase 17.14，2026-10-02 数值互证）：**

* ``RPT_MUTUAL_HOLDRANK_NEW``（北向·A 股）：``HOLD_SHARES``/``HOLD_SHARES_LAST``/
  ``ADD_SHARES_REPAIR`` 单位**股**；``CLOSE_PRICE`` 为**元**（A 股收盘）；
  ``HOLD_MARKET_CAP`` = ``CLOSE_PRICE`` × ``HOLD_SHARES``（中际旭创 2026-06-30
  ``1270 × 73326563 = 93124735010.00`` 逐位一致）→ 单位**元**；
  ``HOLD_SHARES_RATIO`` = (本期−上期)÷上期×100、``ADD_SHARES_AMP`` =
  ``ADD_MARKET_CAP`` ÷ ``HOLD_MARKET_CAP_LAST`` × 100、``FREECAP_RATIO_CHG``/
  ``TOTAL_RATIO_CHG`` **已是百分数**（数值互证全部逐位一致）。
* ``RPT_NORTH_ORG_HOLDRANK_NEW``（北向机构）：``HOLD_SHARES`` **股**、
  ``HOLD_MARKET_CAP`` **元**（部分含港币折算，多数为整元）；``HOLD_SHARES_RATIO``/
  ``HOLD_MARKET_CAP_RATIO``/``ADD_SHARES_AMP`` **已是百分数**；
  ``MUTUAL_TYPE="005"`` 为**北向合计**（香港上海汇丰银行 2026-06-30
  ``HOLD_SHARES=47330195448`` = 001 的 30055378331 + 003 的 17274817117 ✓，
  ``HOLD_MARKET_CAP=1504446656447.76`` = 695415463771.35 + 809031192676.41 ✓）。
  页面 ``load_jgph_table`` 即按 ``MUTUAL_TYPE="005"`` 拉取「机构排行」。

**不暴露字段（严守「不确定不擅自改」）：** ``TOTAL_SHARES_RATIO``（分母口径未核实）、
``PARTICIPANT_NUM``（腾讯控股仅 2，语义存疑）、``FREE_SHARES_RATIO``（港股全空）、
``ACCUM_FUND_INFLOW``/``HOLD_HK_RATIO``/``CHANGE_RATE``（板块指数涨跌，口径未核实）→ 不暴露。
北向机构：``INDEX_CHANGE_RATE``/``REGION_CHANGE_RATE``/``INDEX_REGION_CHANGE_RATE``
（指数/地区涨跌口径未核实）、``MAXHOLD_SECUCODE``/``MAXADD_SECUCODE``（冗余）→ 不暴露。

**留档（本轮不接入）：** ``RPT_MUTUAL_STOCK_NORTHSTA``（北向持股每日个股统计）持续 9701
服务器繁忙（akshare ``stock_hsgt_hold_stock_em``/``stock_hsgt_stock_statistics_em`` 北向分支同样）；
其「北向每日个股」信息已由 Phase 17.14 的 ``RPT_MUTUAL_HOLDRANK_NEW``（季频）与既有
``RPT_MUTUAL_STOCK_HOLDRANKS``（南向日频）部分覆盖。``RPT_MUTUAL_BOARD_HOLDRANK_WEB``
源止于 2024-08-16 已停更；``RPT_MUTUAL_QUOTA`` 额度（001/003 单位百万元、002/004 单位元，
单日快照价值低）。``RPT_MUTUAL_HOLD``（沪深港通持股明细，北向 001/003 季频 + 南向 002/004
日频同表，115 万行）与上表口径重叠且 ``FREE_SHARES_RATIO`` 港股侧异常（建设银行 171.46）→ 留档。

四种视图（``view`` 参数）：

* ``board``（默认）— 北向持股板块排行，``board_type`` ∈ industry/concept/region
  （报表跨多报告期，后端自动锚定最新 ``HOLD_DATE``）。
* ``north`` — 北向持股个股排行，``channel`` ∈ hgt(001)/sgt(003)，缺省最新报告期。
* ``org`` — 北向机构持股排行，``channel`` ∈ north(005 北向合计)/hgt(001)/sgt(003)，缺省最新报告期。
* ``south`` — 南向持股每日个股统计，``channel`` ∈ 002/004，缺省最新交易日。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_BOARD_RANK = "RPT_MUTUAL_BOARD_HOLDRANK_NEW"
_SOUTH_STOCK = "RPT_MUTUAL_STOCK_HOLDRANKS"
_NORTH_STOCK = "RPT_MUTUAL_HOLDRANK_NEW"
_NORTH_ORG = "RPT_NORTH_ORG_HOLDRANK_NEW"

# 板块类型：key → (BOARD_TYPE, 显示名)
_BOARD_TYPES: dict[str, tuple[str, str]] = {
    "industry": ("5", "行业"),
    "concept": ("4", "概念"),
    "region": ("3", "地域"),
}
_DEFAULT_BOARD_TYPE = "industry"

# 南向通道：key → (MUTUAL_TYPE, 显示名)
_SOUTH_CHANNELS: dict[str, tuple[str, str]] = {
    "002": ("002", "港股通(沪)"),
    "004": ("004", "港股通(深)"),
}
_DEFAULT_SOUTH_CHANNEL = "002"

# 北向通道（个股排行 / 机构排行共用）：key → (MUTUAL_TYPE, 显示名)
_NORTH_CHANNELS: dict[str, tuple[str, str]] = {
    "hgt": ("001", "沪股通"),
    "sgt": ("003", "深股通"),
}
_DEFAULT_NORTH_CHANNEL = "hgt"

# 北向机构排行通道：005 为北向合计（=001+003，数值互证），页面「机构排行」即用 005
_ORG_CHANNELS: dict[str, tuple[str, str]] = {
    "north": ("005", "北向合计"),
    "hgt": ("001", "沪股通"),
    "sgt": ("003", "深股通"),
}
_DEFAULT_ORG_CHANNEL = "north"

_HEADER_BOARD = (
    "板块 | 持股只数 | 持股数(亿股) | 持股市值(亿元) | 增持市值(亿元) | 增持幅度(%) | "
    "持股数变动(%) | 占板块比(%) | 重仓股 | 重仓股市值(亿元) | 板块总市值(亿元)"
)
_HEADER_SOUTH = (
    "代码 | 简称 | 收盘价(港元) | 涨跌幅(%) | 持股数(亿股) | 持股市值(亿港元) | "
    "占总股本比(%) | 持股数变动(万股) | 增持市值(亿港元) | 增持幅度(%) | 行业"
)
_HEADER_NORTH = (
    "代码 | 简称 | 收盘价(元) | 涨跌幅(%) | 持股数(亿股) | 机构家数 | 持股市值(亿元) | "
    "占流通股比(%) | 占总股本比(%) | 所属板块"
)
_HEADER_ORG = (
    "机构名称 | 持股只数 | 持股数(亿股) | 持股市值(亿元) | 持股数变动(%) | "
    "持股只数变动(%) | 增持幅度(%)"
)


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


def _f_yi(v, dp: int = 2) -> str:
    """股/元(港元) → 亿（÷1e8）；None 归一「-」。"""
    n = _num(v)
    if n is None:
        return "-"
    return f"{n * 1e-8:.{dp}f}"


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


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def _latest_board_date(board_type: str) -> str:
    """取北向板块排行最新报告期 ``YYYY-MM-DD``（报表跨多报告期，需锚定）。"""
    try:
        rows = _fetch(
            _BOARD_RANK,
            filter_str=f'(BOARD_TYPE="{board_type}")',
            columns="HOLD_DATE",
            sort_col="HOLD_DATE",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt board latest date failed for %s: %s", board_type, exc)
        return ""
    return _d10(rows[0].get("HOLD_DATE")) if rows else ""


def get_hsgt_board_rank(board_type: str = "industry", page_size: int = 100) -> str:
    """北向持股板块排行（东财 RPT_MUTUAL_BOARD_HOLDRANK_NEW，报告期频）。

    Args:
        board_type: industry/concept/region（行业/概念/地域，默认 industry）。
        page_size: 最多返回板块数（默认 100，按持股市值降序）。
    """
    key = str(board_type or "").strip() or _DEFAULT_BOARD_TYPE
    bt, name = _BOARD_TYPES.get(key, _BOARD_TYPES[_DEFAULT_BOARD_TYPE])
    title = f"# 北向持股板块排行 | {name}"
    hd = _latest_board_date(bt)
    cap = max(1, int(page_size))
    filter_str = f'(BOARD_TYPE="{bt}")'
    if hd:
        filter_str += f"(HOLD_DATE='{hd}')"
    try:
        rows = _fetch(
            _BOARD_RANK,
            filter_str=filter_str,
            columns="ALL",
            sort_col="HOLD_MARKET_CAP",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt board rank failed for %s: %s", key, exc)
        return "\n".join(_head(title, "沪深港通持股") + ["⚠️ 北向持股板块排行接口不可用。"])

    if hd:
        title = f"{title} | {hd}"
    lines = _head(title, "沪深港通持股")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_BOARD)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("BOARD_NAME")),
            _txt(r.get("COMPOSITION_QUANTITY")),
            _f_yi(r.get("HOLD_SHARES")),
            _f_yi(r.get("HOLD_MARKET_CAP")),
            _f_yi(r.get("ADD_MARKET_CAP")),
            _f(r.get("ADD_SHARES_AMP")),            # 已是百分数
            _f(r.get("HOLD_SHARES_RATIO")),          # 已是百分数
            _f(r.get("HOLD_BOARD_RATIO")),           # 已是百分数
            _txt(r.get("MAXHOLD_NAME")),
            _f_yi(r.get("MAXHOLD_CAP")),
            _f_yi(r.get("BOARD_MARKET_CAP")),
        ]))
    return "\n".join(lines)


def _latest_south_date(mutual_type: str) -> str:
    """取南向某通道最新持股日期 ``YYYY-MM-DD``（供缺省锚定）。"""
    try:
        rows = _fetch(
            _SOUTH_STOCK,
            filter_str=f'(INTERVAL_TYPE="1")(MUTUAL_TYPE="{mutual_type}")',
            columns="TRADE_DATE",
            sort_col="TRADE_DATE",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt south latest date failed for %s: %s", mutual_type, exc)
        return ""
    return _d10(rows[0].get("TRADE_DATE")) if rows else ""


def get_hsgt_hold_south(
    channel: str = "002", trade_date: str = "", page_size: int = 100
) -> str:
    """南向持股每日个股统计（东财 RPT_MUTUAL_STOCK_HOLDRANKS，日频）。

    Args:
        channel: 002 港股通(沪) / 004 港股通(深)（默认 002）。
        trade_date: 交易日 ``YYYY-MM-DD``；空 → 最新交易日。
        page_size: 最多返回股票数（默认 100，按持股市值降序）。
    """
    key = str(channel or "").strip() or _DEFAULT_SOUTH_CHANNEL
    mt, name = _SOUTH_CHANNELS.get(key, _SOUTH_CHANNELS[_DEFAULT_SOUTH_CHANNEL])
    title = f"# 南向持股个股统计 | {name}"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_south_date(mt)
    cap = max(1, int(page_size))
    filter_str = f'(INTERVAL_TYPE="1")(MUTUAL_TYPE="{mt}")'
    if td:
        filter_str += f"(TRADE_DATE='{td}')"
    try:
        rows = _fetch(
            _SOUTH_STOCK,
            filter_str=filter_str,
            columns="ALL",
            sort_col="HOLD_MARKET_CAP",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt south stock failed for %s: %s", key, exc)
        return "\n".join(_head(title, "沪深港通持股") + ["⚠️ 南向持股个股统计接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title, "沪深港通持股")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_SOUTH)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME")),
            _f(r.get("CLOSE_PRICE")),                # 港元
            _f(r.get("CHANGE_RATE")),                # 已是百分数
            _f_yi(r.get("HOLD_SHARES")),
            _f_yi(r.get("HOLD_MARKET_CAP")),         # 港元 → 亿港元
            _f(r.get("HOLD_SHARES_RATIO")),          # 已是百分数（占总股本比）
            _f(r.get("HOLD_SHARES_CHANGE"), 1e-4),   # 股 → 万股
            _f_yi(r.get("ADD_MARKET_CAP")),          # 港元 → 亿港元
            _f(r.get("ADD_SHARES_AMP")),             # 已是百分数
            _txt(r.get("INDUSTRY")),
        ]))
    return "\n".join(lines)


def _latest_north_date(report: str, date_col: str, mutual_type: str) -> str:
    """取北向某报表最新报告期 ``YYYY-MM-DD``（报表跨多报告期，需锚定）。"""
    try:
        rows = _fetch(
            report,
            filter_str=f'(MUTUAL_TYPE="{mutual_type}")',
            columns=date_col,
            sort_col=date_col,
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt north latest date failed for %s/%s: %s", report, mutual_type, exc)
        return ""
    return _d10(rows[0].get(date_col)) if rows else ""


def get_hsgt_hold_north(
    channel: str = "hgt", trade_date: str = "", page_size: int = 100
) -> str:
    """北向持股个股排行（东财 RPT_MUTUAL_HOLDRANK_NEW，季频）。

    对应东财「沪深港通持股 → 个股排行」（``load_ggph_table``，按 ``HOLD_DATE`` 过滤）。

    Args:
        channel: hgt 沪股通(001) / sgt 深股通(003)（默认 hgt）。
        trade_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回股票数（默认 100，按持股市值降序）。
    """
    key = str(channel or "").strip() or _DEFAULT_NORTH_CHANNEL
    mt, name = _NORTH_CHANNELS.get(key, _NORTH_CHANNELS[_DEFAULT_NORTH_CHANNEL])
    title = f"# 北向持股个股排行 | {name}"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_north_date(_NORTH_STOCK, "HOLD_DATE", mt)
    cap = max(1, int(page_size))
    filter_str = f'(MUTUAL_TYPE="{mt}")'
    if td:
        filter_str += f"(HOLD_DATE='{td}')"
    try:
        rows = _fetch(
            _NORTH_STOCK,
            filter_str=filter_str,
            columns="ALL",
            sort_col="HOLD_MARKET_CAP",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt north stock failed for %s: %s", key, exc)
        return "\n".join(_head(title, "沪深港通持股") + ["⚠️ 北向持股个股排行接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title, "沪深港通持股")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_NORTH)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _f(r.get("CLOSE_PRICE")),                # 元
            _f(r.get("CHANGE_RATE")),                # 已是百分数
            _f_yi(r.get("HOLD_SHARES")),
            _txt(r.get("ORG_QUANTITY")),
            _f_yi(r.get("HOLD_MARKET_CAP")),         # 元 → 亿元
            _f(r.get("FREE_SHARES_RATIO")),          # 已是百分数（占流通股比）
            _f(r.get("TOTAL_SHARES_RATIO")),         # 已是百分数（占总股本比）
            _txt(r.get("BOARD_NAME")),
        ]))
    return "\n".join(lines)


def get_hsgt_hold_org(
    channel: str = "north", trade_date: str = "", page_size: int = 100
) -> str:
    """北向机构持股排行（东财 RPT_NORTH_ORG_HOLDRANK_NEW，季频）。

    对应东财「沪深港通持股 → 机构排行」（``load_jgph_table``，``MUTUAL_TYPE="005"`` 北向合计）。

    Args:
        channel: north 北向合计(005) / hgt 沪股通(001) / sgt 深股通(003)（默认 north）。
        trade_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回机构数（默认 100，按持股市值降序）。
    """
    key = str(channel or "").strip() or _DEFAULT_ORG_CHANNEL
    mt, name = _ORG_CHANNELS.get(key, _ORG_CHANNELS[_DEFAULT_ORG_CHANNEL])
    title = f"# 北向机构持股排行 | {name}"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_north_date(_NORTH_ORG, "END_DATE", mt)
    cap = max(1, int(page_size))
    filter_str = f'(MUTUAL_TYPE="{mt}")'
    if td:
        filter_str += f"(END_DATE='{td}')"
    try:
        rows = _fetch(
            _NORTH_ORG,
            filter_str=filter_str,
            columns="ALL",
            sort_col="HOLD_MARKET_CAP",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hsgt north org failed for %s: %s", key, exc)
        return "\n".join(_head(title, "沪深港通持股") + ["⚠️ 北向机构持股排行接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title, "沪深港通持股")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_ORG)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("HOLD_ORG_NAME")),
            _txt(r.get("COMPOSITION_QUANTITY")),
            _f_yi(r.get("HOLD_SHARES")),
            _f_yi(r.get("HOLD_MARKET_CAP")),         # 元 → 亿元
            _f(r.get("HOLD_SHARES_RATIO")),          # 已是百分数（持股数变动）
            _f(r.get("COMPOSITION_QUANTITY_RATIO")),  # 已是百分数（持股只数变动）
            _f(r.get("ADD_SHARES_AMP")),             # 已是百分数（增持幅度）
        ]))
    return "\n".join(lines)
