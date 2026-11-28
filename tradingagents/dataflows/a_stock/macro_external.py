"""宏观·对外经济（Phase 17.23）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/hgjck.html``（页 JS ``cjsj/cn/hgjck.js``）：
  ``RPT_ECONOMY_CUSTOMS``（海关进出口增减情况一览表**月度**，224 行），
  列 ``REPORT_DATE,TIME,EXIT_BASE,IMPORT_BASE,EXIT_BASE_SAME,IMPORT_BASE_SAME,
  EXIT_BASE_SEQUENTIAL,IMPORT_BASE_SEQUENTIAL,EXIT_ACCUMULATE,IMPORT_ACCUMULATE,
  EXIT_ACCUMULATE_SAME,IMPORT_ACCUMULATE_SAME``。
* 页面 ``https://data.eastmoney.com/cjsj/hjwh.html``（页 JS ``cjsj/cn/hjwh.js``）：
  ``RPT_ECONOMY_GOLD_CURRENCY``（外汇和黄金储备**月度**，224 行），
  列 ``REPORT_DATE,TIME,GOLD_RESERVES,GOLD_RESERVES_SAME,GOLD_RESERVES_SEQUENTIAL,
  FOREX,FOREX_SAME,FOREX_SEQUENTIAL``。
* 页面 ``https://data.eastmoney.com/cjsj/fdi.html``（页 JS ``cjsj/cn/fdi.js``，Phase 17.26）：
  ``RPT_ECONOMY_FDI_NEW``（外商直接投资**年度**，43 行），
  列 ``REPORT_DATE,ACTUAL_FOREIGN,ACTUAL_FOREIGN_SAME``。

**与既有宏观 feature 的分工：** ``macro_gdp``/``macro_cpi``/``macro_pmi`` 为总量/物价/景气；
``macro_rrr``/``macro_credit``/``macro_supply`` 为货币/信贷/流动性；``macro_retail``/
``macro_industrial``/``macro_investment`` 为实体需求/产出。本模块补齐**外部均衡**
（进出口 / 外汇黄金储备），口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* 海关 ``EXIT_BASE``（当月出口）/``IMPORT_BASE``（当月进口）/``EXIT_ACCUMULATE``（累计出口）/
  ``IMPORT_ACCUMULATE``（累计进口）原始单位为**美元**；页 JS ``fieldfmt(v.EXIT_BASE, {omit:false,
  zoom:-5})`` 的 ``zoom:-5`` 表示**缩小 1e5 倍** → 单位**亿美元**（2026-08 当月出口
  ``401440956.924 ÷ 1e5 = 4014.41`` 亿美元 ✓；累计出口 ``2923838647.644 ÷ 1e5 = 29238.39``
  亿美元 ✓）。同比/环比**已是百分数**（页 JS ``fieldfmt({showcolor:true, fix:'%'})``；2026-08
  出口同比 25.0% / 环比 0.91% ✓）。
* 外汇黄金储备 ``FOREX``（国家外汇储备）/``GOLD_RESERVES``（黄金储备）单位**亿美元**
  （页 JS ``fieldfmt({num:2, omit:false, trim:true})`` 无 zoom；2026-08 外汇 34383.25 亿美元
  ≈ 3.44 万亿美元、黄金 3500.8 亿美元 ✓）；同比/环比**已是百分数**（2026-08 外汇同比 3.50% ✓）。

* （Phase 17.26）外商直接投资 ``ACTUAL_FOREIGN``（当年实际使用）单位**亿美元**
  （页 JS ``fieldfmt({num:2, trim:true})`` 无 zoom；2025 年 1046.6 亿美元 ≈ 1047 亿、
  2024 年 1162.377 亿美元 ✓）；``ACTUAL_FOREIGN_SAME``（同比）**为小数，需 ×100 转百分数**
  （页 JS ``fieldfmt(v.ACTUAL_FOREIGN_SAME, {zoom:2, showcolor:true, fix:'%'})`` 的 ``zoom:2``
  = 放大 100 倍；2025 同比 −0.09960366 = 1046.6÷1162.377−1 → −9.96% ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``TIME``（中文月份文本，与 ISO ``REPORT_DATE`` 重复）
→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_CUSTOMS = "RPT_ECONOMY_CUSTOMS"
_RESERVES = "RPT_ECONOMY_GOLD_CURRENCY"
_FDI = "RPT_ECONOMY_FDI_NEW"

_CUSTOMS_HEADER = (
    "月份 | 出口当月(亿美元) | 出口同比(%) | 出口环比(%) | 进口当月(亿美元) | 进口同比(%) | "
    "进口环比(%) | 出口累计(亿美元) | 出口累计同比(%) | 进口累计(亿美元) | 进口累计同比(%)"
)
_RESERVES_HEADER = (
    "月份 | 外汇储备(亿美元) | 外汇储备同比(%) | 外汇储备环比(%) | "
    "黄金储备(亿美元) | 黄金储备同比(%) | 黄金储备环比(%)"
)
_FDI_HEADER = "年份 | 当年实际使用(亿美元) | 同比(%)"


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


def get_macro_customs(limit: int = 36) -> str:
    """海关进出口增减情况月度（东财 RPT_ECONOMY_CUSTOMS，亿美元）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 海关进出口"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _CUSTOMS,
            columns=(
                "REPORT_DATE,EXIT_BASE,IMPORT_BASE,EXIT_BASE_SAME,IMPORT_BASE_SAME,"
                "EXIT_BASE_SEQUENTIAL,IMPORT_BASE_SEQUENTIAL,EXIT_ACCUMULATE,"
                "IMPORT_ACCUMULATE,EXIT_ACCUMULATE_SAME,IMPORT_ACCUMULATE_SAME"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro customs failed: %s", exc)
        return "\n".join(_head(title, "海关进出口") + ["⚠️ 海关进出口接口不可用。"])

    lines = _head(title, "海关进出口")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_CUSTOMS_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],               # YYYY-MM
            _f(r.get("EXIT_BASE"), 1e-5),                 # 美元 → 亿美元
            _f(r.get("EXIT_BASE_SAME")),                  # 已是百分数
            _f(r.get("EXIT_BASE_SEQUENTIAL")),
            _f(r.get("IMPORT_BASE"), 1e-5),               # 美元 → 亿美元
            _f(r.get("IMPORT_BASE_SAME")),
            _f(r.get("IMPORT_BASE_SEQUENTIAL")),
            _f(r.get("EXIT_ACCUMULATE"), 1e-5),           # 美元 → 亿美元
            _f(r.get("EXIT_ACCUMULATE_SAME")),
            _f(r.get("IMPORT_ACCUMULATE"), 1e-5),         # 美元 → 亿美元
            _f(r.get("IMPORT_ACCUMULATE_SAME")),
        ]))
    return "\n".join(lines)


def get_macro_reserves(limit: int = 36) -> str:
    """外汇和黄金储备月度（东财 RPT_ECONOMY_GOLD_CURRENCY，亿美元）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 外汇和黄金储备"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _RESERVES,
            columns=(
                "REPORT_DATE,FOREX,FOREX_SAME,FOREX_SEQUENTIAL,"
                "GOLD_RESERVES,GOLD_RESERVES_SAME,GOLD_RESERVES_SEQUENTIAL"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro reserves failed: %s", exc)
        return "\n".join(_head(title, "外汇和黄金储备") + ["⚠️ 外汇和黄金储备接口不可用。"])

    lines = _head(title, "外汇和黄金储备")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_RESERVES_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],       # YYYY-MM
            _f(r.get("FOREX"), 1.0),              # 亿美元
            _f(r.get("FOREX_SAME")),              # 已是百分数
            _f(r.get("FOREX_SEQUENTIAL")),
            _f(r.get("GOLD_RESERVES"), 1.0),      # 亿美元
            _f(r.get("GOLD_RESERVES_SAME")),      # 已是百分数
            _f(r.get("GOLD_RESERVES_SEQUENTIAL")),
        ]))
    return "\n".join(lines)


def get_macro_fdi(limit: int = 20) -> str:
    """外商直接投资年度（东财 RPT_ECONOMY_FDI_NEW，亿美元）。

    Args:
        limit: 最多返回年数（默认 20，按年份降序）。
    """
    title = "# 外商直接投资"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _FDI,
            columns="REPORT_DATE,ACTUAL_FOREIGN,ACTUAL_FOREIGN_SAME",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro fdi failed: %s", exc)
        return "\n".join(_head(title, "外商直接投资") + ["⚠️ 外商直接投资接口不可用。"])

    lines = _head(title, "外商直接投资")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_FDI_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:4],               # YYYY
            _f(r.get("ACTUAL_FOREIGN")),                  # 亿美元
            _f(r.get("ACTUAL_FOREIGN_SAME"), 100.0),      # 小数 → 百分数（zoom:2）
        ]))
    return "\n".join(lines)
