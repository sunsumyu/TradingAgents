"""机构持仓股（Phase 17.15）— 东财数据中心 zlsj 域（主力数据·机构持仓股）。

数据源（东财数据中心·主力数据/机构持仓股，2026-10-02 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/zlsj/``（页 JS ``zlsj/default.js``），六张「机构持仓股」表
  （``stat`` 1 基金 / 2 QFII / 3 社保 / 4 券商 / 5 保险 / 6 信托）由页面专用端点
  ``/dataapi/zlsj/list`` 提供；其底层 datacenter 报表为
  ``reportName=RPT_MAIN_ORGHOLD``（每股票 × 每机构类型 × 每报告期一行，975851 行），
  字段与 ``/dataapi/zlsj/list`` 完全一致，故直接走标准 datacenter 端点。

**量纲核验（本工单核心，2026-10-02 数值互证）：**

* ``TOTAL_SHARES``（持股总数）/ ``FREE_SHARES`` / ``HOLDCHA_NUM``（变动数量）单位**股**；
  ``HOLD_VALUE``（持股市值）/ ``FREE_MARKET_CAP`` / ``HOLDCHA_VALUE`` 单位**元**——
  ``HOLD_VALUE ÷ TOTAL_SHARES = 收盘价``（中际旭创 2026-06-30 ``272710423590 ÷ 214732617
  = 1270.0`` ✓；新易盛 ``607.0`` ✓；寒武纪 ``1595.55`` ✓）。
* ``FREESHARES_RATIO``（占流通股比）/ ``TOTALSHARES_RATIO``（占总股本比）/
  ``HOLDCHA_RATIO``（变动比例）**已是百分数**（页 JS ``toFixed2(v.TOTALSHARES_RATIO)``、
  ``toFixed2(v.HOLDCHA_RATIO)``，无 ÷100）。
* ``HOULD_NUM`` 为**持有机构家数**（页表头「持有{基金/QFII/…}家数(家)」）。
* ``HOLDCHA`` 为**持仓变动文字**（增仓 / 减仓 / 不变 / 新进）。

**机构类型映射（页 JS ``type_names = ['基金','QFII','社保','券商','保险','信托']``）：**
``fund``→01 基金 / ``qfii``→02 QFII / ``social``→03 社保 / ``broker``→04 券商 /
``insurance``→05 保险 / ``trust``→06 信托（缺省 ``fund``）。

**不暴露字段（严守「不确定不擅自改」）：** ``QCHANGE_RATE``（区间涨跌幅口径未核实）、
``FREESHARES_RATIO_CHANGE``（仅 ±1 标记，语义未核实）、``ORG_TYPE="00"``（机构汇总）/
``"07"``（其他）——页面未展示、语义未核实 → 不暴露。

报告期由 ``RPT_MAIN_REPORTDATE``（113 期，最新 2026-06-30）自动发现，缺省取最新。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_ORGHOLD = "RPT_MAIN_ORGHOLD"
_REPORTDATE = "RPT_MAIN_REPORTDATE"

# 机构类型：key → (ORG_TYPE, 显示名)
_ORG_TYPES: dict[str, tuple[str, str]] = {
    "fund": ("01", "基金"),
    "qfii": ("02", "QFII"),
    "social": ("03", "社保"),
    "broker": ("04", "券商"),
    "insurance": ("05", "保险"),
    "trust": ("06", "信托"),
}
_DEFAULT_ORG_TYPE = "fund"

_HEADER = (
    "代码 | 简称 | 持仓机构数(家) | 持股总数(万股) | 持股市值(亿元) | 占流通股比(%) | "
    "占总股本比(%) | 持股变化 | 变动数量(万股) | 变动比例(%)"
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


def _latest_report_date() -> str:
    """取最新报告期 ``YYYY-MM-DD``（RPT_MAIN_REPORTDATE，跨多报告期需锚定）。"""
    try:
        rows = _fetch(
            _REPORTDATE,
            filter_str="",
            columns="REPORT_DATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("inst hold latest report date failed: %s", exc)
        return ""
    return _d10(rows[0].get("REPORT_DATE")) if rows else ""


def get_inst_hold_rank(
    org_type: str = "fund", report_date: str = "", page_size: int = 100
) -> str:
    """机构持仓股排行（东财 RPT_MAIN_ORGHOLD，季频）。

    对应东财「主力数据 → 机构持仓股」六表（基金/QFII/社保/券商/保险/信托）。

    Args:
        org_type: fund/qfii/social/broker/insurance/trust（默认 fund）。
        report_date: 报告期 ``YYYY-MM-DD``；空 → 最新报告期。
        page_size: 最多返回股票数（默认 100，按持股市值降序）。
    """
    key = str(org_type or "").strip() or _DEFAULT_ORG_TYPE
    ot, name = _ORG_TYPES.get(key, _ORG_TYPES[_DEFAULT_ORG_TYPE])
    title = f"# 机构持仓股 | {name}"
    rd = str(report_date or "").strip()
    if not rd:
        rd = _latest_report_date()
    cap = max(1, int(page_size))
    filter_str = f'(ORG_TYPE="{ot}")'
    if rd:
        filter_str += f"(REPORT_DATE='{rd}')"
    try:
        rows = _fetch(
            _ORGHOLD,
            filter_str=filter_str,
            columns="ALL",
            sort_col="HOLD_VALUE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("inst hold rank failed for %s: %s", key, exc)
        return "\n".join(_head(title, "机构持仓股") + ["⚠️ 机构持仓股接口不可用。"])

    if rd:
        title = f"{title} | {rd}"
    lines = _head(title, "机构持仓股")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _txt(r.get("HOULD_NUM")),
            _f(r.get("TOTAL_SHARES"), 1e-4),          # 股 → 万股
            _f(r.get("HOLD_VALUE"), 1e-8),            # 元 → 亿元
            _f(r.get("FREESHARES_RATIO")),            # 已是百分数
            _f(r.get("TOTALSHARES_RATIO")),           # 已是百分数
            _txt(r.get("HOLDCHA")),
            _f(r.get("HOLDCHA_NUM"), 1e-4),           # 股 → 万股
            _f(r.get("HOLDCHA_RATIO")),               # 已是百分数
        ]))
    return "\n".join(lines)
