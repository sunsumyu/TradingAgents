"""宏观·增长与需求（Phase 17.22）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/xfp.html``（页 JS ``cjsj/cn/xfp.js``）：
  ``RPT_ECONOMY_TOTAL_RETAIL``（社会消费品零售总额**月度**，209 行），
  列 ``REPORT_DATE,TIME,RETAIL_TOTAL,RETAIL_TOTAL_SAME,RETAIL_TOTAL_SEQUENTIAL,
  RETAIL_TOTAL_ACCUMULATE,RETAIL_ACCUMULATE_SAME``。
* 页面 ``https://data.eastmoney.com/cjsj/gyzjz.html``（页 JS ``cjsj/cn/gyzjz.js``）：
  ``RPT_ECONOMY_INDUS_GROW``（规模以上工业增加值增长**月度**，205 行），
  列 ``REPORT_DATE,TIME,BASE_SAME,BASE_ACCUMULATE``。
* 页面 ``https://data.eastmoney.com/cjsj/gdzctz.html``（页 JS ``cjsj/cn/gdzctz.js``）：
  ``RPT_ECONOMY_ASSET_INVEST``（城镇固定资产投资**月度**，161 行），
  列 ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE``。

**与既有宏观 feature 的分工：** ``macro_gdp``/``macro_cpi``/``macro_pmi``
（``macro_analysis.py``，akshare 国家统计局）为总量/物价/景气；``macro_rrr``/``macro_credit``/
``macro_supply``（``macro_money.py``，东财 cjsj）为货币/信贷/流动性。本模块补齐**实体需求与
产出**（消费 / 工业 / 投资），三者口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* 社零 ``RETAIL_TOTAL``（当月）/``RETAIL_TOTAL_ACCUMULATE``（累计）单位**亿元**
  （2026-08 当月 39824.4 亿元、累计 327568.8 亿元 ≈ 32.8 万亿 ✓；页 JS ``fieldfmt(v.RETAIL_TOTAL,
  {num:2, omit:false, trim:false})`` 无 zoom）；``RETAIL_TOTAL_SAME``（同比）/``RETAIL_TOTAL_SEQUENTIAL``
  （环比）/``RETAIL_ACCUMULATE_SAME``（累计同比）**已是百分数**（页 JS ``fieldfmt({showcolor:true,
  fix:'%'})``；2026-08 同比 0.4%、环比 2.06% ✓）。
* 工业增加值 ``BASE_SAME``（当月同比）/``BASE_ACCUMULATE``（累计同比）**已是百分数**
  （页 JS ``fieldfmt({num:1, fix:'%'})``；2026-08 当月同比 5.2%、累计 5.3% ✓）；本表**无绝对量**，
  仅增长口径。
* 固投 ``BASE``（当月）/``BASE_ACCUMULATE``（自年初累计）单位**亿元**（2026-08 当月 32764 亿元、
  自年初累计 293092 亿元 ✓）；``BASE_SAME``（同比）/``BASE_SEQUENTIAL``（环比）**已是百分数**
  （2026-08 同比 -13.51%、环比 -3.52% ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``TIME``（中文月份文本，与 ISO ``REPORT_DATE`` 重复）
→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_RETAIL = "RPT_ECONOMY_TOTAL_RETAIL"
_INDUS = "RPT_ECONOMY_INDUS_GROW"
_INVEST = "RPT_ECONOMY_ASSET_INVEST"

_RETAIL_HEADER = "月份 | 当月(亿元) | 同比(%) | 环比(%) | 累计(亿元) | 累计同比(%)"
_INDUS_HEADER = "月份 | 同比增长(%) | 累计增长(%)"
_INVEST_HEADER = "月份 | 当月(亿元) | 同比(%) | 环比(%) | 自年初累计(亿元)"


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


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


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


def get_macro_retail(limit: int = 36) -> str:
    """社会消费品零售总额月度（东财 RPT_ECONOMY_TOTAL_RETAIL）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 社会消费品零售总额"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _RETAIL,
            columns=(
                "REPORT_DATE,RETAIL_TOTAL,RETAIL_TOTAL_SAME,RETAIL_TOTAL_SEQUENTIAL,"
                "RETAIL_TOTAL_ACCUMULATE,RETAIL_ACCUMULATE_SAME"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro retail failed: %s", exc)
        return "\n".join(_head(title, "社会消费品零售总额") + ["⚠️ 社会消费品零售总额接口不可用。"])

    lines = _head(title, "社会消费品零售总额")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_RETAIL_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],           # YYYY-MM
            _f(r.get("RETAIL_TOTAL"), 2),             # 亿元
            _f(r.get("RETAIL_TOTAL_SAME")),           # 已是百分数
            _f(r.get("RETAIL_TOTAL_SEQUENTIAL")),
            _f(r.get("RETAIL_TOTAL_ACCUMULATE"), 2),  # 亿元
            _f(r.get("RETAIL_ACCUMULATE_SAME")),
        ]))
    return "\n".join(lines)


def get_macro_industrial(limit: int = 36) -> str:
    """规模以上工业增加值增长月度（东财 RPT_ECONOMY_INDUS_GROW）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 工业增加值增长"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _INDUS,
            columns="REPORT_DATE,BASE_SAME,BASE_ACCUMULATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro industrial failed: %s", exc)
        return "\n".join(_head(title, "工业增加值增长") + ["⚠️ 工业增加值接口不可用。"])

    lines = _head(title, "工业增加值增长")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_INDUS_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],  # YYYY-MM
            _f(r.get("BASE_SAME"), 1),        # 已是百分数
            _f(r.get("BASE_ACCUMULATE"), 1),
        ]))
    return "\n".join(lines)


def get_macro_investment(limit: int = 36) -> str:
    """城镇固定资产投资月度（东财 RPT_ECONOMY_ASSET_INVEST）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 城镇固定资产投资"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _INVEST,
            columns="REPORT_DATE,BASE,BASE_SAME,BASE_SEQUENTIAL,BASE_ACCUMULATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro investment failed: %s", exc)
        return "\n".join(_head(title, "城镇固定资产投资") + ["⚠️ 城镇固定资产投资接口不可用。"])

    lines = _head(title, "城镇固定资产投资")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_INVEST_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],       # YYYY-MM
            _f(r.get("BASE"), 2),                 # 亿元
            _f(r.get("BASE_SAME")),               # 已是百分数
            _f(r.get("BASE_SEQUENTIAL")),
            _f(r.get("BASE_ACCUMULATE"), 2),      # 亿元
        ]))
    return "\n".join(lines)
