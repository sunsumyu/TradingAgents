"""宏观·财政收支（Phase 17.24）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/czsr.html``（页 JS ``cjsj/cn/czsr.js``）：
  ``RPT_ECONOMY_INCOME``（财政收入**月度**，216 行），列
  ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE,ACCUMULATE_SAME``。
* 页面 ``https://data.eastmoney.com/cjsj/qgsssr.html``（页 JS ``cjsj/cn/qgsssr.js``）：
  ``RPT_ECONOMY_TAX``（全国税收收入**季度**，84 行），列
  ``REPORT_DATE,TIME,TAX_INCOME,TAX_INCOME_SAME,TAX_INCOME_SEQUENTIAL``。

**与既有宏观 feature 的分工：** ``macro_gdp``/``macro_cpi``/``macro_pmi`` 为总量/物价/景气；
``macro_rrr``/``macro_credit``/``macro_supply`` 为货币/信贷/流动性；``macro_retail``/
``macro_industrial``/``macro_investment`` 为实体需求/产出；``macro_customs``/``macro_reserves``
为外部均衡。本模块补齐**财政收支**（财政收入 / 税收收入），口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* 财政收入 ``BASE``（当月）/``BASE_ACCUMULATE``（累计）单位**亿元**
  （页 JS ``fieldfmt(v.BASE, {num:2, omit:false, trim:true})`` 无 zoom；2026-08 当月 12937 亿元、
  累计 156633 亿元 ≈ 15.7 万亿 ✓）；``BASE_SAME``（同比）/``BASE_SEQUENTIAL``（环比）/
  ``ACCUMULATE_SAME``（累计同比）**已是百分数**（页 JS ``fieldfmt({showcolor:true, fix:'%'})``
  无 zoom；2026-08 同比 4.68%、环比 -42.88%、累计同比 5.7% ✓）。
* 税收收入 ``TAX_INCOME``（季度累计）单位**亿元**（页 JS ``fieldfmt({num:2, omit:false, trim:true})``
  无 zoom；2026 年第 1-2 季度 97865 亿元 ✓）；``TAX_INCOME_SAME``（较上年同期）**已是百分数**
  （页 JS ``fieldfmt({showcolor:true, fix:'%'})`` 无 zoom；2026H1 同比 5.3% ✓）；
  ``TAX_INCOME_SEQUENTIAL``（季度环比）**为小数，需 ×100 转百分数**
  （页 JS ``fieldfmt(v.TAX_INCOME_SEQUENTIAL, {zoom:2, showcolor:true, fix:'%'})`` 的 ``zoom:2``
  = 放大 100 倍；2026Q2 单季 97865−48505=49360 亿元 ÷ 48505 − 1 = 0.01762705 → 1.76% ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``TIME``（中文月份/季度文本，与 ISO ``REPORT_DATE``
重复）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_INCOME = "RPT_ECONOMY_INCOME"
_TAX = "RPT_ECONOMY_TAX"

_INCOME_HEADER = "月份 | 当月(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)"
_TAX_HEADER = "季度 | 税收收入合计(亿元) | 较上年同期(%) | 季度环比(%)"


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


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _quarter(v) -> str:
    """``2026-06-01`` → ``2026-Q2``。"""
    s = _d10(v)
    if len(s) < 7:
        return "-"
    try:
        month = int(s[5:7])
    except ValueError:
        return "-"
    return f"{s[:4]}-Q{(month - 1) // 3 + 1}" if 1 <= month <= 12 else "-"


def _fetch(
    report: str,
    *,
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
            "filter": "",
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


def get_macro_fiscal_income(limit: int = 36) -> str:
    """财政收入月度（东财 RPT_ECONOMY_INCOME，亿元）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 财政收入"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _INCOME,
            columns=(
                "REPORT_DATE,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE,"
                "ACCUMULATE_SAME"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro fiscal income failed: %s", exc)
        return "\n".join(_head(title, "财政收入") + ["⚠️ 财政收入接口不可用。"])

    lines = _head(title, "财政收入")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_INCOME_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],        # YYYY-MM
            _f(r.get("BASE")),                     # 亿元
            _f(r.get("BASE_SAME")),                # 已是百分数
            _f(r.get("BASE_SEQUENTIAL")),
            _f(r.get("BASE_ACCUMULATE")),          # 亿元
            _f(r.get("ACCUMULATE_SAME")),
        ]))
    return "\n".join(lines)


def get_macro_tax(limit: int = 24) -> str:
    """全国税收收入季度（东财 RPT_ECONOMY_TAX，亿元）。

    Args:
        limit: 最多返回季度数（默认 24，按报告期降序）。
    """
    title = "# 全国税收收入"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _TAX,
            columns="REPORT_DATE,TAX_INCOME,TAX_INCOME_SAME,TAX_INCOME_SEQUENTIAL",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro tax failed: %s", exc)
        return "\n".join(_head(title, "全国税收收入") + ["⚠️ 全国税收收入接口不可用。"])

    lines = _head(title, "全国税收收入")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_TAX_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _quarter(r.get("REPORT_DATE")),        # YYYY-Qn
            _f(r.get("TAX_INCOME")),               # 亿元
            _f(r.get("TAX_INCOME_SAME")),          # 已是百分数
            _f(r.get("TAX_INCOME_SEQUENTIAL"), 100.0),  # 小数 → 百分数（zoom:2）
        ]))
    return "\n".join(lines)
