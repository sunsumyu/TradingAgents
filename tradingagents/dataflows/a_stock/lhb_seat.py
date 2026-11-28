"""龙虎榜·营业部统计（Phase 17.34）— 东财数据中心 lhb 域营业部维度。

数据源（东财数据中心·龙虎榜，2026-11-14 实测核实 code=0；页 JS ``lhb/default.js``）：

* 页面 ``https://data.eastmoney.com/stock/lhb.html``「每日活跃席位」页签（页 JS
  ``load_hyyyb``）：``RPT_OPERATEDEPT_ACTIVE``（营业部上榜明细，1372506 行全历史），
  列 ``OPERATEDEPT_NAME,ONLIST_DATE,BUYER_APPEAR_NUM,SELLER_APPEAR_NUM,TOTAL_BUYAMT,
  TOTAL_SELLAMT,TOTAL_NETAMT,BUY_STOCK,OPERATEDEPT_CODE,SECURITY_NAME_ABBR,
  OPERATEDEPT_CODE_OLD,ORG_NAME_ABBR``；页端排序 ``TOTAL_NETAMT`` desc；
  支持个股日过滤 ``(ONLIST_DATE='YYYY-MM-DD')``（2026-11-13 实测 194 行）。
* 同页「营业部上榜统计」页签（页 JS ``load_yybsbtj``）：
  ``RPT_OPERATEDEPT_LIST_STATISTICS``（10806 行），列 ``OPERATEDEPT_CODE,
  OPERATEDEPT_NAME,STATISTICSCYCLE,AMOUNT,SALES_ONLIST_TIMES,ACT_BUY,
  TOTAL_BUYER_SALESTIMES,ACT_SELL,TOTAL_SELLER_SALESTIMES,OPERATEDEPT_CODE_OLD,
  ORG_NAME_ABBR``；页端排序 ``AMOUNT`` desc；周期过滤 ``(STATISTICSCYCLE="01")``
  实测 994 行（榜首深股通专用 772.7 亿元 ✓）。
* 同页「营业部排行」页签（页 JS ``load_yybph``）：``RPT_RATEDEPT_RETURNT_RANKING``
  （10787 行），列 ``OPERATEDEPT_CODE,OPERATEDEPT_NAME,STATISTICSCYCLE,
  AVERAGE_INCREASE_1DAY,RISE_PROBABILITY_1DAY,TOTAL_BUYER_SALESTIMES_1DAY,
  AVERAGE_INCREASE_2DAY,…（2/3/5/10 日同构）,OPERATEDEPT_CODE_OLD``；页端排序
  ``TOTAL_BUYER_SALESTIMES_1DAY`` desc。

**与既有 feature 的分工：** ``dragon_tiger``（个股榜单席位明细）、``seat_activity``/
``stock_activity``（买卖明细聚合）、``lhb_org_daily``/``lhb_org_seat``/
``lhb_stock_statistic``（Phase 17.31 机构/个股统计视图）之后，本模块补齐 **营业部
维度**三视图（每日活跃上榜明细 / 上榜统计 / 上榜后回报排行），lhb 域收口。

**周期码（与 Phase 17.31 同款，页 JS ``STATISTICSCYCLE``）：** ``01``=近一月、
``02``=近三月、``03``=近六月、``04``=近一年（缺省 04）。

**量纲核验（本工单核心，2026-11-14 数值互证）：**

* 金额 ``TOTAL_BUYAMT``/``TOTAL_SELLAMT``/``TOTAL_NETAMT``/``AMOUNT``/``ACT_BUY``/
  ``ACT_SELL`` 单位**元**，页 JS ``formatter: {zoom:-4, num:2, showcolor}`` → ×1e-4 =
  **万元**展示（文投控股 600715 榜单：民生证券慈溪影清路营业部买入 344271922 元 =
  34427.19 万 ✓；深股通专用近一月 AMOUNT 77271832264.07 元 = 7727183.23 万 ✓）。
* ``RISE_PROBABILITY_*``（上涨概率）**已是百分数**（页 JS ``fix:'%'`` 无 zoom）；
  ``AVERAGE_INCREASE_*``（上榜后 N 日平均涨跌幅）**已是百分数**（页 JS
  ``fix:'%'``，西部证券上海分公司近一月 1 日均值 10.04 对应上榜后次日 10.04% ✓）。
* ``BUYER_APPEAR_NUM``/``SELLER_APPEAR_NUM``/``SALES_ONLIST_TIMES``/
  ``TOTAL_BUYER_SALESTIMES*`` 为次数（整数），无换算。
* 恒等式 ``TOTAL_NETAMT = TOTAL_BUYAMT − TOTAL_SELLAMT`` 实测成立（344271922 − 0 =
  344271922 ✓）。
* ``BUY_STOCK`` 为**空格分隔的多代码列表**（营业部一日可上榜多股，如
  ``123291.SZ 120329.SZ 600715.SH``）；``SECURITY_NAME_ABBR`` 仅为其中一股简称 →
  后端单代码时拼 ``名称(代码)``、多代码时仅列去后缀代码，不拼接名称以免张冠李戴。

**不暴露字段（严守「不确定不擅自改」）：** ``OPERATEDEPT_CODE``/``OPERATEDEPT_CODE_OLD``
（内部编码，与展示名重复）；``MARKET``/``PERIOD`` 等中文文本列（源表未返回）→ 不暴露。

**字段形态注记：** ``RPT_RATEDEPT_RETURNT_RANKING`` **无** ``ORG_NAME_ABBR`` 字段
（简称即 ``OPERATEDEPT_NAME`` 短名，如「国泰海通」）→ 简称列统一走 ``_abbr()``
（``ORG_NAME_ABBR`` 缺失时回退 ``OPERATEDEPT_NAME``），三视图解析器零改动。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_SEAT_ACTIVE = "RPT_OPERATEDEPT_ACTIVE"
_SEAT_STAT = "RPT_OPERATEDEPT_LIST_STATISTICS"
_SEAT_RETURN = "RPT_RATEDEPT_RETURNT_RANKING"

_CYCLES = {"01": "近一月", "02": "近三月", "03": "近六月", "04": "近一年"}

_SEAT_DAILY_HEADER = (
    "上榜日期 | 营业部简称 | 营业部全称 | 买入次数 | 卖出次数 | "
    "买入额(万元) | 卖出额(万元) | 净额(万元) | 上榜股"
)
_SEAT_STAT_HEADER = (
    "统计周期 | 营业部简称 | 营业部全称 | 上榜次数 | "
    "动用资金总额(万元) | 买入资金(万元) | 买入次数 | 卖出资金(万元) | 卖出次数"
)
_SEAT_RETURN_HEADER = (
    "统计周期 | 营业部简称 | 营业部全称 | "
    "上榜后1日平均涨幅(%) | 1日上涨概率(%) | 1日样本数 | "
    "上榜后2日平均涨幅(%) | 2日上涨概率(%) | 2日样本数 | "
    "上榜后3日平均涨幅(%) | 3日上涨概率(%) | 3日样本数 | "
    "上榜后5日平均涨幅(%) | 5日上涨概率(%) | 5日样本数 | "
    "上榜后10日平均涨幅(%) | 10日上涨概率(%) | 10日样本数"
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


def _abbr(r: dict) -> str:
    """营业部简称：``ORG_NAME_ABBR`` 缺失时回退 ``OPERATEDEPT_NAME``。

    实测：``RPT_RATEDEPT_RETURNT_RANKING`` 无 ``ORG_NAME_ABBR`` 字段（简称即
    ``OPERATEDEPT_NAME`` 短名，如「国泰海通」）；其余两表简称/全称两列俱在。
    """
    return str(r.get("ORG_NAME_ABBR") or r.get("OPERATEDEPT_NAME") or "").strip()


def _stock_label(code: str, name: str) -> str:
    """上榜股：``BUY_STOCK`` 为空格分隔的多代码列表（营业部一日可上榜多股）。

    单代码 → ``文投控股(600715)``；多代码 → 逐个去交易所后缀并列
    （``SECURITY_NAME_ABBR`` 仅为其中一股名称，多股时不拼接以免张冠李戴）。
    """
    codes = [c.strip().split(".")[0] for c in str(code or "").split() if c.strip()]
    n = str(name or "").strip()
    if len(codes) == 1:
        return f"{n}({codes[0]})" if n else codes[0]
    if codes:
        return " ".join(codes)
    return n or "-"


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


def get_lhb_seat_daily(date: str = "", limit: int = 200) -> str:
    """每日活跃营业部（东财 RPT_OPERATEDEPT_ACTIVE，按上榜日，当日全量）。

    Args:
        date: 上榜日 ``YYYY-MM-DD``；缺省取**最新上榜日**（当日全量）。
        limit: 最多返回行数（缺省 200，按净额降序；单日全量约 200-400 行）。
    """
    cap = max(1, int(limit))
    target = str(date or "").strip()
    try:
        if not target:
            probe = _fetch(
                _SEAT_ACTIVE,
                columns="ONLIST_DATE",
                filter_str="",
                sort_col="ONLIST_DATE",
                sort_type="-1",
                cap=1,
            )
            target = _d10(probe[0].get("ONLIST_DATE")) if probe else ""
        rows = []
        if target:
            rows = _fetch(
                _SEAT_ACTIVE,
                columns="ALL",
                filter_str=f"(ONLIST_DATE='{target}')",
                sort_col="TOTAL_NETAMT",
                sort_type="-1",
                cap=cap,
            )
        rows.sort(
            key=lambda r: (
                _num(r.get("TOTAL_NETAMT")) is None,
                -(_num(r.get("TOTAL_NETAMT")) or 0.0),
                _abbr(r),
            )
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb seat daily failed: %s", exc)
        return "\n".join(_head("# 每日活跃营业部", "每日活跃营业部") + ["⚠️ 每日活跃营业部接口不可用。"])

    title = f"# 每日活跃营业部 | {target}" if target else "# 每日活跃营业部"
    lines = _head(title, "每日活跃营业部")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_SEAT_DAILY_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("ONLIST_DATE")),
            _abbr(r),                                  # 简称
            str(r.get("OPERATEDEPT_NAME") or "-"),     # 全称
            str(r.get("BUYER_APPEAR_NUM") if r.get("BUYER_APPEAR_NUM") is not None else "-"),
            str(r.get("SELLER_APPEAR_NUM") if r.get("SELLER_APPEAR_NUM") is not None else "-"),
            _wan(r.get("TOTAL_BUYAMT")),               # 元 → 万元
            _wan(r.get("TOTAL_SELLAMT")),
            _wan(r.get("TOTAL_NETAMT")),
            _stock_label(r.get("BUY_STOCK"), r.get("SECURITY_NAME_ABBR")),
        ]))
    return "\n".join(lines)


def get_lhb_seat_statistic(cycle: str = "04", limit: int = 200) -> str:
    """营业部上榜统计（东财 RPT_OPERATEDEPT_LIST_STATISTICS，按统计周期）。

    Args:
        cycle: ``01``近一月 / ``02``近三月 / ``03``近六月 / ``04``近一年（缺省 04）。
        limit: 最多返回行数（缺省 200，按动用资金总额降序）。
    """
    cap = max(1, int(limit))
    cyc = str(cycle or "04").strip()
    if cyc not in _CYCLES:
        cyc = "04"
    try:
        rows = _fetch(
            _SEAT_STAT,
            columns="ALL",
            filter_str=f'(STATISTICSCYCLE="{cyc}")',
            sort_col="AMOUNT",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb seat statistic failed: %s", exc)
        return "\n".join(_head("# 营业部上榜统计", "营业部上榜统计") + ["⚠️ 营业部上榜统计接口不可用。"])

    title = f"# 营业部上榜统计 | {_cycle_label(cyc)}"
    lines = _head(title, "营业部上榜统计")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_SEAT_STAT_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _cycle_label(cyc),
            _abbr(r),
            str(r.get("OPERATEDEPT_NAME") or "-"),
            str(r.get("SALES_ONLIST_TIMES") if r.get("SALES_ONLIST_TIMES") is not None else "-"),
            _wan(r.get("AMOUNT")),                     # 元 → 万元
            _wan(r.get("ACT_BUY")),
            str(r.get("TOTAL_BUYER_SALESTIMES") if r.get("TOTAL_BUYER_SALESTIMES") is not None else "-"),
            _wan(r.get("ACT_SELL")),
            str(r.get("TOTAL_SELLER_SALESTIMES") if r.get("TOTAL_SELLER_SALESTIMES") is not None else "-"),
        ]))
    return "\n".join(lines)


def get_lhb_seat_return(cycle: str = "04", limit: int = 200) -> str:
    """营业部回报排行（东财 RPT_RATEDEPT_RETURNT_RANKING，上榜后 N 日表现）。

    Args:
        cycle: ``01``近一月 / ``02``近三月 / ``03``近六月 / ``04``近一年（缺省 04）。
        limit: 最多返回行数（缺省 200，按 1 日样本数降序——页端默认排序）。
    """
    cap = max(1, int(limit))
    cyc = str(cycle or "04").strip()
    if cyc not in _CYCLES:
        cyc = "04"
    try:
        rows = _fetch(
            _SEAT_RETURN,
            columns="ALL",
            filter_str=f'(STATISTICSCYCLE="{cyc}")',
            sort_col="TOTAL_BUYER_SALESTIMES_1DAY",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("lhb seat return failed: %s", exc)
        return "\n".join(_head("# 营业部回报排行", "营业部回报排行") + ["⚠️ 营业部回报排行接口不可用。"])

    title = f"# 营业部回报排行 | {_cycle_label(cyc)}"
    lines = _head(title, "营业部回报排行")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_SEAT_RETURN_HEADER)
    for r in rows:
        cells = [
            _cycle_label(cyc),
            _abbr(r),
            str(r.get("OPERATEDEPT_NAME") or "-"),
        ]
        for d in ("1", "2", "3", "5", "10"):
            cells.append(_f(r.get(f"AVERAGE_INCREASE_{d}DAY")))    # 已是百分数
            cells.append(_f(r.get(f"RISE_PROBABILITY_{d}DAY")))    # 已是百分数
            cells.append(str(r.get(f"TOTAL_BUYER_SALESTIMES_{d}DAY")
                             if r.get(f"TOTAL_BUYER_SALESTIMES_{d}DAY") is not None else "-"))
        lines.append(" | ".join(cells))
    return "\n".join(lines)
