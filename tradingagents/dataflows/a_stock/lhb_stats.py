"""龙虎榜·机构与个股统计（Phase 17.31）— 东财数据中心 lhb 域。

数据源（东财数据中心·龙虎榜，2026-10-05 实测核实 success=True）：

* 页面 ``https://data.eastmoney.com/stock/jgmmtj.html``（页 JS ``lhb/jgmmtj.js``）：
  ``RPT_ORGANIZATION_TRADE_DETAILSNEW``（机构买卖每日统计，108912 行），列
  ``SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_DATE,CLOSE_PRICE,CHANGE_RATE,BUY_TIMES,
  SELL_TIMES,BUY_AMT,SELL_AMT,NET_BUY_AMT,ACCUM_AMOUNT,RATIO,TURNOVERRATE,FREECAP,
  EXPLANATION,D1/D2/D5/D10_CLOSE_ADJCHRATE,MARKET``。
* 页面 ``https://data.eastmoney.com/stock/jgstatistic.html``（页 JS ``lhb/jgstatistic.js``）：
  ``RPT_ORGANIZATION_SEATNEW``（机构席位追踪，6297 行），列 ``SECURITY_CODE,
  SECURITY_NAME_ABBR,BOARD_NAME,CLOSE_PRICE,CHANGE_RATE,AMOUNT,ONLIST_TIMES,BUY_AMT,
  BUY_TIMES,SELL_AMT,SELL_TIMES,NET_BUY_AMT,M1/M3/M6/Y1_CLOSE_ADJCHRATE,
  STATISTICSCYCLE``。
* 页面 ``https://data.eastmoney.com/stock/stockstatistic.html``（页 JS
  ``lhb/stockstatistic.js``）：``RPT_BILLBOARD_TRADEALLNEW``（个股上榜统计，8247 行），列
  ``SECURITY_CODE,SECURITY_NAME_ABBR,LATEST_TDATE,CLOSE_PRICE,CHANGE_RATE,
  BILLBOARD_TIMES,BILLBOARD_BUY_AMT,BILLBOARD_SELL_AMT,BILLBOARD_NET_BUY,
  BILLBOARD_DEAL_AMT,ORG_BUY_TIMES,ORG_SELL_TIMES,ORG_NET_BUY,ORG_BUY_AMT,
  ORG_SELL_AMT,IPCT1M,IPCT3M,IPCT6M,IPCT1Y,STATISTICS_CYCLE``。

**与既有 feature 的分工：** ``dragon_tiger``（东财 ``RPT_DAILYBILLBOARD_DETAILSNEW``，Phase 8）
为**个股榜单买卖席位明细**；``seat_activity``/``stock_activity`` 聚合买卖明细报表。本模块为
**机构/个股统计视图**（机构买卖每日统计、机构席位追踪、个股上榜统计），口径互补不重叠。

**周期码（页 HTML ``#filter_xwmmzz`` 实测）：** ``01``=近一月、``02``=近三月、``03``=近六月、
``04``=近一年（缺省 04）。

**量纲核验（本工单核心，2026-10-05 数值互证）：**

* 金额 ``BUY_AMT``/``SELL_AMT``/``NET_BUY_AMT``/``ACCUM_AMOUNT``/``AMOUNT``/
  ``BILLBOARD_*_AMT``/``BILLBOARD_NET_BUY``/``ORG_*`` 单位**元**，页 JS
  ``formatter: {zoom:-4, num:2}`` → ×1e-4 = **万元**展示（茅台 2013-01-28 净额
  -553856176.87 元 = -55385.62 万 ✓）。
* ``RATIO``（净买额占比）/``TURNOVERRATE``（换手率）/``CHANGE_RATE``（涨跌幅）/
  ``D*_CLOSE_ADJCHRATE``/``M*_CLOSE_ADJCHRATE``/``IPCT*`` **已是百分数**（百瑞吉 2026-09-30
  净买 3465259.5 / 总成交 538731900 = 0.6432% = RATIO ✓）。
* ``FREECAP`` 单位**亿元**（茅台 2013-01-28 流通市值 1853.15 亿 ✓）。
* 恒等式 ``净买额 = 买入额 − 卖出额`` 实测成立（科力股份近一年：4314013452.81 −
  4587651848.12 = −273638395.31 = BILLBOARD_NET_BUY ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``D1/D2/D3/D5/D10_CLOSE_ADJCHRATE``（上榜后
N 日涨跌幅，最新数据期实测恒 NULL——上榜后未满期，页 JS 亦按空展示）→ 不暴露；
``MARKET``/``PERIOD``（市场/周期中文文本，与 ``STATISTICS_CYCLE`` 参数重复）；
``SECUCODE``/``*_CODE``（内部编码）、``BOARD_CODE``/``SECURITY_TYPE_CODE``/
``TRADE_MARKET_CODE``/``OPERATEDEPT_CODE(_OLD)``（与展示名重复）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_ORG_DAILY = "RPT_ORGANIZATION_TRADE_DETAILSNEW"
_ORG_SEAT = "RPT_ORGANIZATION_SEATNEW"
_STOCK_STAT = "RPT_BILLBOARD_TRADEALLNEW"

_CYCLES = {"01": "近一月", "02": "近三月", "03": "近六月", "04": "近一年"}

_ORG_DAILY_HEADER = (
    "上榜日期 | 代码 | 简称 | 收盘价(元) | 涨跌幅(%) | 买方机构数 | 卖方机构数 | "
    "机构买入总额(万元) | 机构卖出总额(万元) | 机构买入净额(万元) | 市场总成交额(万元) | "
    "净买额占比(%) | 换手率(%) | 流通市值(亿) | 上榜原因"
)
_ORG_SEAT_HEADER = (
    "统计周期 | 代码 | 简称 | 所属板块 | 收盘价(元) | 涨跌幅(%) | 成交金额(万元) | "
    "上榜次数 | 买入额(万元) | 买入次数 | 卖出额(万元) | 卖出次数 | 净买额(万元) | "
    "近1月(%) | 近3月(%) | 近6月(%) | 近1年(%)"
)
_STOCK_STAT_HEADER = (
    "统计周期 | 代码 | 简称 | 最近上榜日 | 收盘价(元) | 涨跌幅(%) | 上榜次数 | "
    "龙虎榜买入额(万元) | 龙虎榜卖出额(万元) | 龙虎榜净买额(万元) | 龙虎榜总成交额(万元) | "
    "买方机构次数 | 卖方机构次数 | 机构买入净额(万元) | 机构买入总额(万元) | "
    "机构卖出总额(万元) | 近1月(%) | 近3月(%) | 近6月(%) | 近1年(%)"
)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _f(v, dp: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "-"
    return f"{n:.{dp}f}"


def _wan(v) -> str:
    """元 → 万元（页 JS zoom:-4）。"""
    n = _num(v)
    return "-" if n is None else f"{n / 1e4:.2f}"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _cycle_label(cycle: str) -> str:
    return _CYCLES.get(cycle, "近一年")


def _fetch(
    report: str,
    *,
    columns: str,
    filter_str: str,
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


def get_lhb_org_daily(date: str = "", limit: int = 200) -> str:
    """机构买卖每日统计（东财 RPT_ORGANIZATION_TRADE_DETAILSNEW）。

    Args:
        date: 上榜日 ``YYYY-MM-DD``；缺省取**最新上榜日**（当日全量）。
        limit: 最多返回行数（缺省 200；单日全量约 40-100 行）。
    """
    title = "# 机构买卖每日统计"
    cap = max(1, int(limit))
    target = str(date or "").strip()
    try:
        if not target:
            probe = _fetch(
                _ORG_DAILY,
                columns="TRADE_DATE",
                filter_str="",
                sort_col="TRADE_DATE",
                sort_type="-1",
                cap=1,
            )
            if not probe:
                rows = []
            else:
                target = _d10(probe[0].get("TRADE_DATE"))
                rows = _fetch(
                    _ORG_DAILY,
                    columns="ALL",
                    filter_str=f"(TRADE_DATE='{target}')" if target and target != "-" else "",
                    sort_col="SECURITY_CODE",
                    sort_type="1",
                    cap=cap,
                )
        else:
            rows = _fetch(
                _ORG_DAILY,
                columns="ALL",
                filter_str=f"(TRADE_DATE='{target}')",
                sort_col="SECURITY_CODE",
                sort_type="1",
                cap=cap,
            )
        rows.sort(key=lambda r: str(r.get("SECURITY_CODE") or ""))
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb org daily failed: %s", exc)
        return "\n".join(_head(title, "机构买卖每日统计") + ["⚠️ 机构买卖统计接口不可用。"])

    lines = _head(title, "机构买卖每日统计")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_ORG_DAILY_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("TRADE_DATE")),                 # 上榜日
            str(r.get("SECURITY_CODE") or "-"),        # 代码
            str(r.get("SECURITY_NAME_ABBR") or "-"),   # 简称
            _f(r.get("CLOSE_PRICE")),                  # 收盘价 元
            _f(r.get("CHANGE_RATE")),                  # 已是百分数
            str(r.get("BUY_TIMES") if r.get("BUY_TIMES") is not None else "-"),
            str(r.get("SELL_TIMES") if r.get("SELL_TIMES") is not None else "-"),
            _wan(r.get("BUY_AMT")),                    # 元 → 万元
            _wan(r.get("SELL_AMT")),
            _wan(r.get("NET_BUY_AMT")),
            _wan(r.get("ACCUM_AMOUNT")),               # 市场总成交额
            _f(r.get("RATIO")),                        # 已是百分数
            _f(r.get("TURNOVERRATE")),
            _f(r.get("FREECAP")),                      # 亿元
            str(r.get("EXPLANATION") or "-"),          # 上榜原因
        ]))
    return "\n".join(lines)


def get_lhb_org_seat(cycle: str = "04", limit: int = 200) -> str:
    """机构席位追踪（东财 RPT_ORGANIZATION_SEATNEW，按统计周期）。

    Args:
        cycle: ``01``近一月 / ``02``近三月 / ``03``近六月 / ``04``近一年（缺省 04）。
        limit: 最多返回行数（缺省 200，按上榜次数降序）。
    """
    title = "# 机构席位追踪"
    cap = max(1, int(limit))
    cyc = str(cycle or "04").strip()
    if cyc not in _CYCLES:
        cyc = "04"
    try:
        rows = _fetch(
            _ORG_SEAT,
            columns="ALL",
            filter_str=f'(STATISTICSCYCLE="{cyc}")',
            sort_col="ONLIST_TIMES,SECURITY_CODE",
            sort_type="-1,1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb org seat failed: %s", exc)
        return "\n".join(_head(title, "机构席位追踪") + ["⚠️ 机构席位追踪接口不可用。"])

    lines = _head(title, "机构席位追踪")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_ORG_SEAT_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _cycle_label(cyc),                          # 统计周期
            str(r.get("SECURITY_CODE") or "-"),
            str(r.get("SECURITY_NAME_ABBR") or "-"),
            str(r.get("BOARD_NAME") or "-"),            # 所属板块
            _f(r.get("CLOSE_PRICE")),
            _f(r.get("CHANGE_RATE")),
            _wan(r.get("AMOUNT")),                      # 龙虎榜成交金额
            str(r.get("ONLIST_TIMES") if r.get("ONLIST_TIMES") is not None else "-"),
            _wan(r.get("BUY_AMT")),
            str(r.get("BUY_TIMES") if r.get("BUY_TIMES") is not None else "-"),
            _wan(r.get("SELL_AMT")),
            str(r.get("SELL_TIMES") if r.get("SELL_TIMES") is not None else "-"),
            _wan(r.get("NET_BUY_AMT")),
            _f(r.get("M1_CLOSE_ADJCHRATE")),            # 已是百分数
            _f(r.get("M3_CLOSE_ADJCHRATE")),
            _f(r.get("M6_CLOSE_ADJCHRATE")),
            _f(r.get("Y1_CLOSE_ADJCHRATE")),
        ]))
    return "\n".join(lines)


def get_lhb_stock_statistic(cycle: str = "04", limit: int = 200) -> str:
    """个股上榜统计（东财 RPT_BILLBOARD_TRADEALLNEW，按统计周期）。

    Args:
        cycle: ``01``近一月 / ``02``近三月 / ``03``近六月 / ``04``近一年（缺省 04）。
        limit: 最多返回行数（缺省 200，按上榜次数降序）。
    """
    title = "# 个股上榜统计"
    cap = max(1, int(limit))
    cyc = str(cycle or "04").strip()
    if cyc not in _CYCLES:
        cyc = "04"
    try:
        rows = _fetch(
            _STOCK_STAT,
            columns="ALL",
            filter_str=f'(STATISTICS_CYCLE="{cyc}")',
            sort_col="BILLBOARD_TIMES,SECURITY_CODE",
            sort_type="-1,1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb stock statistic failed: %s", exc)
        return "\n".join(_head(title, "个股上榜统计") + ["⚠️ 个股上榜统计接口不可用。"])

    lines = _head(title, "个股上榜统计")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_STOCK_STAT_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _cycle_label(cyc),
            str(r.get("SECURITY_CODE") or "-"),
            str(r.get("SECURITY_NAME_ABBR") or "-"),
            _d10(r.get("LATEST_TDATE")),               # 最近上榜日
            _f(r.get("CLOSE_PRICE")),
            _f(r.get("CHANGE_RATE")),
            str(r.get("BILLBOARD_TIMES") if r.get("BILLBOARD_TIMES") is not None else "-"),
            _wan(r.get("BILLBOARD_BUY_AMT")),
            _wan(r.get("BILLBOARD_SELL_AMT")),
            _wan(r.get("BILLBOARD_NET_BUY")),
            _wan(r.get("BILLBOARD_DEAL_AMT")),
            str(r.get("ORG_BUY_TIMES") if r.get("ORG_BUY_TIMES") is not None else "-"),
            str(r.get("ORG_SELL_TIMES") if r.get("ORG_SELL_TIMES") is not None else "-"),
            _wan(r.get("ORG_NET_BUY")),
            _wan(r.get("ORG_BUY_AMT")),
            _wan(r.get("ORG_SELL_AMT")),
            _f(r.get("IPCT1M")),                        # 已是百分数
            _f(r.get("IPCT3M")),
            _f(r.get("IPCT6M")),
            _f(r.get("IPCT1Y")),
        ]))
    return "\n".join(lines)
