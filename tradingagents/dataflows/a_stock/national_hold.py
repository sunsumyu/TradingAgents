"""国家队 / 重要机构持股（Phase 17.12）— 东财数据中心 gjdcg 域。

数据源（东财数据中心·国家队持股，2026-10-02 实测核实 code=0）：

* ``https://datacenter-web.eastmoney.com/api/data/v1/get``
  - ``reportName=RPT_NATIONAL_STATISTICS``（**个股明细**，每股每报告期一行，
    另带 5 类机构分项 ``TOTALSHARES_SUM_0..4`` / ``MARKETCAP_SUM_0..4`` /
    ``SHARESRATIO_SUM_0..4``）
  - ``reportName=RPT_NATIONAL_LATESTSTATS``（**最新概览**，单行，合计 + 5 类机构分项）
  - ``reportName=RPT_NATIONAL_INDUSTRY_STATISTICS``（**行业分布**，每行业每报告期一行）
  - ``reportName=RPT_NATIONAL_ORGHOLD_STATISTICS``（**机构统计**，每机构每报告期一行）

**机构分项下标映射（页 JS `/gjdcg/default.js` chart2 明确，2026-10-02 核实）：**

======  ================  ==========================================
下标    机构              说明
======  ================  ==========================================
_0      证金持股          中国证券金融股份有限公司
_1      汇金持股          中央汇金（投资 + 资产管理）
_2      证金资管持股      证金资管（中证金融资产管理计划）
_3      外汇局持股        国家外汇管理局系
_4      证金定制基金持股  证金定制基金
======  ================  ==========================================

**量纲核验（三重互证，2026-10-02）：**

* 持股数 ``TOTAL_SHARES*`` / ``TOTALSHARES_SUM_*`` 单位为**股**；
  持股市值 ``MARKET_CAP*`` / ``MARKETCAP_SUM_*`` 单位为**元**。
  互证：中国银行 2026-06-30 ``TOTAL_SHARES_SUM=198543095918`` 股 × 收盘 ≈
  ``MARKET_CAP_SUM=1135666508650.96`` 元（5.72 元/股，与当日 B 股/A 股区间自洽）；
  ``SHARES_RATIO_SUM=61.61869891`` 与 198543095918 / 总股本 ≈ 61.6% 吻合。
* ``SHARES_RATIO*`` / ``AVG_SHARES_RATIO`` **已是百分数**（页 JS ``emfield.bfb`` =
  ``fieldfmt(v, {num: 5521, omit: false})``，无 ``fix:'%'``，即按源值直出；
  中国银行 61.61869891 → 显示 61.62%）。
* ``RPT_NATIONAL_LATESTSTATS`` 的 ``MARKETCAPRATIO_SUM_*`` 为**小数**（非百分数），
  ×100 为百分数。互证：汇金 ``MARKETCAP_SUM_1=3108853460705.09`` /
  ``MARKET_CAP_SUM=3332048836118.33`` = 0.933015574984 = 93.30%，与源值一致。
* ``HX300_CLOSE_PRICE`` 为沪深300收盘点位；``CHANGE_RATE``/``SHARES_RATIO_CHANGE``
  为**百分数/百分点**（页 JS ``emfield.bfb_c`` / ``{num:2, fix:'%'}``）。

**不暴露字段（严守「不确定不擅自改」）：** ``NATIONAL_HOLD_TYPE`` 分类码语义
未在页 JS / HTML 中核实（``default.js`` 中不含该标识），暂不对外暴露。

四种视图（``view`` 参数）：

* ``summary``（默认）— 最新概览，合计 + 5 类机构市值/占比。
* ``stocks`` — 个股明细（``trade_date`` 报告期，缺省最新）。
* ``industry`` — 行业分布（按平均持股比例降序）。
* ``orgs`` — 机构统计（按市值变动降序）。

报告期频率（季/半年/年）→ TTL 默认。``pageSize`` 服务端上限 500/页，本模块自动分页。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

_STATISTICS = "RPT_NATIONAL_STATISTICS"
_LATEST = "RPT_NATIONAL_LATESTSTATS"
_INDUSTRY = "RPT_NATIONAL_INDUSTRY_STATISTICS"
_ORGHOLD = "RPT_NATIONAL_ORGHOLD_STATISTICS"

# 机构分项下标 → 显示名（页 JS chart2 mapping，核实）
_ORG_INDEX: list[tuple[int, str]] = [
    (0, "证金持股"),
    (1, "汇金持股"),
    (2, "证金资管持股"),
    (3, "外汇局持股"),
    (4, "证金定制基金持股"),
]

_HEADER_SUMMARY = "主体 | 持股市值(亿元) | 占总市值比例(%)"
_HEADER_STOCKS = (
    "代码 | 简称 | 机构数 | 持股数(亿股) | 持股市值(亿元) | 持股比例(%) | "
    "持股变动(亿股) | 市值变动(亿元) | 比例变动(pp)"
)
_HEADER_INDUSTRY = (
    "行业 | 平均持股比例(%) | 机构数 | 行业公司数 | 持股数(亿股) | "
    "持股市值(亿元) | 行业总市值(亿元)"
)
_HEADER_ORGS = (
    "机构名称 | 持仓股票数 | 持股数(亿股) | 持股市值(亿元) | 持股比例合计(%) | "
    "持股变动(亿股) | 市值变动(亿元) | 平均持股比例(%)"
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
    """股/元 → 亿（÷1e8）；0/None 归一「-」。"""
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


def _latest_report_date(report: str) -> str:
    """取某报表最新报告期 ``YYYY-MM-DD``（供缺省锚定）。"""
    try:
        rows = _fetch(
            report,
            filter_str="",
            columns="REPORT_DATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("national hold latest date failed for %s: %s", report, exc)
        return ""
    return _d10(rows[0].get("REPORT_DATE")) if rows else ""


def _head(title: str) -> list[str]:
    return [
        title,
        "# Source: 东财 datacenter (国家队持股)",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_national_hold_summary() -> str:
    """国家队持股最新概览（东财 RPT_NATIONAL_LATESTSTATS）。

    输出：主体（合计/证金/汇金/证金资管/外汇局/证金定制基金）| 持股市值(亿元) |
    占总市值比例(%)。比例字段源为小数，×100 归一为百分数。
    """
    title = "# 国家队持股概览"
    try:
        rows = _fetch(
            _LATEST,
            filter_str="",
            columns="ALL",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("national hold summary failed: %s", exc)
        return "\n".join(_head(title) + ["⚠️ 国家队持股概览接口不可用。"])

    if not rows:
        return "\n".join(_head(title) + ["⚠️ 无数据。"])
    row = rows[0]
    title = f"{title} | {_d10(row.get('REPORT_DATE'))}"
    lines = _head(title)
    lines.append(_HEADER_SUMMARY)

    # 合计占比 = 5 类机构分项占比之和（源为小数）→ ×100
    parts = []
    for idx, _ in _ORG_INDEX:
        parts.append(_num(row.get(f"MARKETCAPRATIO_SUM_{idx}")) or 0.0)
    total_ratio = sum(parts) * 100.0
    lines.append(f"合计 | {_f_yi(row.get('MARKET_CAP_SUM'))} | {total_ratio:.2f}")
    for idx, name in _ORG_INDEX:
        cap = row.get(f"MARKETCAP_SUM_{idx}")
        if idx == 4 and cap is None:
            cap = row.get("MARKETCAPS_SUM_4")
        ratio = row.get(f"MARKETCAPRATIO_SUM_{idx}")
        lines.append(f"{name} | {_f_yi(cap)} | {_f(ratio, 100.0)}")
    return "\n".join(lines)


def get_national_hold_stocks(trade_date: str = "", page_size: int = 100) -> str:
    """国家队持有个股明细（东财 RPT_NATIONAL_STATISTICS）。

    Args:
        trade_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回股票数（默认 100，按持股比例降序）。
    """
    title = "# 国家队持有个股"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_report_date(_STATISTICS)
    cap = max(1, int(page_size))
    filter_str = f"(REPORT_DATE='{td}')" if td else ""
    try:
        rows = _fetch(
            _STATISTICS,
            filter_str=filter_str,
            columns="ALL",
            sort_col="SHARES_RATIO_SUM",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("national hold stocks failed: %s", exc)
        return "\n".join(_head(title) + ["⚠️ 国家队持有个股接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_STOCKS)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _txt(r.get("ORG_NUM")),
            _f_yi(r.get("TOTAL_SHARES_SUM")),
            _f_yi(r.get("MARKET_CAP_SUM")),
            _f(r.get("SHARES_RATIO_SUM")),           # 已是百分数
            _f_yi(r.get("TOTAL_SHARES_CHANGE")),
            _f_yi(r.get("MARKET_CAP_CHANGE")),
            _f(r.get("SHARES_RATIO_CHANGE")),        # 已是百分点
        ]))
    return "\n".join(lines)


def get_national_hold_industry(trade_date: str = "", page_size: int = 100) -> str:
    """国家队持股行业分布（东财 RPT_NATIONAL_INDUSTRY_STATISTICS）。

    Args:
        trade_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回行业数（默认 100，按平均持股比例降序）。
    """
    title = "# 国家队持股行业分布"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_report_date(_INDUSTRY)
    cap = max(1, int(page_size))
    filter_str = f"(REPORT_DATE='{td}')" if td else ""
    try:
        rows = _fetch(
            _INDUSTRY,
            filter_str=filter_str,
            columns="ALL",
            sort_col="AVG_SHARES_RATIO",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("national hold industry failed: %s", exc)
        return "\n".join(_head(title) + ["⚠️ 国家队持股行业分布接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_INDUSTRY)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("INDUSTRY_NAME")),
            _f(r.get("AVG_SHARES_RATIO")),            # 已是百分数
            _txt(r.get("HOLD_COUNT")),
            _txt(r.get("INDUSTRY_COUNT")),
            _f_yi(r.get("TOTAL_SHARES")),
            _f_yi(r.get("HOLD_MARKET_CAP")),
            _f_yi(r.get("INDUSTRY_MARKET_CAP")),
        ]))
    return "\n".join(lines)


def get_national_hold_orgs(trade_date: str = "", page_size: int = 100) -> str:
    """国家队持股机构统计（东财 RPT_NATIONAL_ORGHOLD_STATISTICS）。

    Args:
        trade_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回机构数（默认 100，按市值变动降序）。
    """
    title = "# 国家队持股机构统计"
    td = str(trade_date or "").strip()
    if not td:
        td = _latest_report_date(_ORGHOLD)
    cap = max(1, int(page_size))
    filter_str = f"(REPORT_DATE='{td}')" if td else ""
    try:
        rows = _fetch(
            _ORGHOLD,
            filter_str=filter_str,
            columns="ALL",
            sort_col="MARKET_CAP_CHG",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("national hold orgs failed: %s", exc)
        return "\n".join(_head(title) + ["⚠️ 国家队持股机构统计接口不可用。"])

    if td:
        title = f"{title} | {td}"
    lines = _head(title)
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER_ORGS)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("HOLDER_NAME")),
            _txt(r.get("HOLD_COUNT")),
            _f_yi(r.get("TOTAL_SHARES")),
            _f_yi(r.get("HOLD_MARKET_CAP")),
            _f(r.get("TOTAL_SHARES_RATIO")),          # 已是百分数（可 >100，机构汇总口径）
            _f_yi(r.get("TOTAL_SHARES_CHG")),
            _f_yi(r.get("MARKET_CAP_CHG")),
            _f(r.get("AVG_SHARES_RATIO")),            # 已是百分数
        ]))
    return "\n".join(lines)
