"""宏观·利率与国债收益率（Phase 17.28）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-10-04 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/globalRateLPR.html``（页 JS
  ``newstatic/js/cjsj/globalratelpr.js``）：``RPTA_WEB_RATE``（贷款利率，1576 行），
  列 ``TRADE_DATE,LPR1Y,LPR5Y,RATE_1,RATE_2``。
* 页面 ``https://data.eastmoney.com/cjsj/zmgzsyl.html``（页 JS
  ``newstatic/js/cjsj/zmgzsyl.js``）：``RPTA_WEB_TREASURYYIELD``（中美国债收益率，日度，
  9357 行），列 ``SOLAR_DATE,EMM00588704,EMM00166462,EMM00166466,EMM00166469,
  EMM01276014,EMG00001306,EMG00001308,EMG00001310,EMG00001312,EMG01339436``。

**与既有宏观 feature 的分工：** ``macro_rrr``/``macro_credit``/``macro_supply`` 为货币/
信贷/流动性；``macro_fiscal_income``/``macro_tax`` 为财政收支。本模块补齐**利率体系**——
LPR 月度报价（现行贷款定价锚）+ 贷款基准利率（历史调整）+ 中美国债收益率曲线（无风险
利率锚），口径互补不重叠。

**量纲核验（本工单核心，2026-10-04 数值互证）：**

* ``LPR1Y``/``LPR5Y``（LPR 月度报价，自 2019-08 起）/``RATE_1``（贷款基准:1年内）/
  ``RATE_2``（贷款基准:5年以上）**已是百分数**（页 JS 图表名即 ``LPR_1Y利率(%)``；
  2026-09-20 LPR1Y 3.0%、LPR5Y 3.5% ✓）；``RATE_1``/``RATE_2`` 自 2015-10-24 后**冻结**
  （基准利率时代结束，LPR 接棒，历史调整序列保留）；``TRADE_DATE`` 为公布日。
* 国债收益率列名为 **EMM/EMG 指标码**，语义自页 JS 图表配置反解：``EMM00588704``=
  中国2年、``EMM00166462``=中国5年、``EMM00166466``=中国10年、``EMM00166469``=中国30年、
  ``EMM01276014``=中国10Y-2Y利差、``EMG00001306/08/10/12``=美国2/5/10/30年、
  ``EMG01339436``=美国10Y-2Y利差；**已是百分数**（2026-09-30 中国10年 1.6822%、
  2026-10-02 美国10年 5.28% ✓）；``SOLAR_DATE`` 为交易日。

**不暴露字段（严守「不确定不擅自改」）：** ``EMM00000024``/``EMG00159635``
（中国/美国 GDP 实际年增率，2026 实测恒 NULL，宏观 GDP 已有 ``macro_gdp``）→ 不暴露；
节假日休市日各行部分列为 NULL → 以 ``-`` 占位。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_LPR = "RPTA_WEB_RATE"
_TREASURY = "RPTA_WEB_TREASURYYIELD"

_LPR_HEADER = "日期 | LPR_1Y(%) | LPR_5Y(%) | 贷款基准:1年内(%) | 贷款基准:5年以上(%)"
_TREASURY_HEADER = (
    "日期 | 中债2年(%) | 中债5年(%) | 中债10年(%) | 中债30年(%) | 中债10Y-2Y(%) | "
    "美债2年(%) | 美债5年(%) | 美债10年(%) | 美债30年(%) | 美债10Y-2Y(%)"
)

# RPTA_WEB_TREASURYYIELD 指标码 → 收益率列（语义自页 JS 图表配置反解）
_TREASURY_CODES = (
    "EMM00588704",  # 中国国债收益率:2年
    "EMM00166462",  # 中国国债收益率:5年
    "EMM00166466",  # 中国国债收益率:10年
    "EMM00166469",  # 中国国债收益率:30年
    "EMM01276014",  # 中国国债收益率:10年-2年
    "EMG00001306",  # 美国国债收益率:2年
    "EMG00001308",  # 美国国债收益率:5年
    "EMG00001310",  # 美国国债收益率:10年
    "EMG00001312",  # 美国国债收益率:30年
    "EMG01339436",  # 美国国债收益率:10年-2年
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


def get_macro_lpr(limit: int = 36) -> str:
    """LPR 报价与贷款基准利率（东财 RPTA_WEB_RATE，%）。

    Args:
        limit: 最多返回行数（默认 36，按公布日降序）。
    """
    title = "# LPR报价与贷款基准利率"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _LPR,
            columns="TRADE_DATE,LPR1Y,LPR5Y,RATE_1,RATE_2",
            sort_col="TRADE_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro lpr failed: %s", exc)
        return "\n".join(_head(title, "LPR报价") + ["⚠️ LPR报价接口不可用。"])

    lines = _head(title, "LPR报价")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_LPR_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("TRADE_DATE")),  # YYYY-MM-DD
            _f(r.get("LPR1Y")),         # 已是百分数
            _f(r.get("LPR5Y")),
            _f(r.get("RATE_1")),
            _f(r.get("RATE_2")),
        ]))
    return "\n".join(lines)


def get_macro_treasury_yield(limit: int = 60) -> str:
    """中美国债收益率日度（东财 RPTA_WEB_TREASURYYIELD，%）。

    Args:
        limit: 最多返回交易日数（默认 60，按日期降序）。
    """
    title = "# 中美国债收益率"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _TREASURY,
            columns="SOLAR_DATE," + ",".join(_TREASURY_CODES),
            sort_col="SOLAR_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro treasury yield failed: %s", exc)
        return "\n".join(_head(title, "中美国债收益率") + ["⚠️ 中美国债收益率接口不可用。"])

    lines = _head(title, "中美国债收益率")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_TREASURY_HEADER)
    for r in rows:
        lines.append(" | ".join(
            [_d10(r.get("SOLAR_DATE"))] + [_f(r.get(c)) for c in _TREASURY_CODES]
        ))
    return "\n".join(lines)
