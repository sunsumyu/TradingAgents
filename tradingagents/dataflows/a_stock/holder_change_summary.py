"""股东/高管增减持·市场概况（Phase 17.36）— 东财数据中心 gdggcg 域汇总时序。

数据源（东财数据中心·股东/高管增减持，2026-11-15 实测核实 code=0；页
``https://data.eastmoney.com/gdggcg/`` 市场概况图，页 JS
``newstatic/js/gdggcg/default.js`` ``scgk_chart.getData``）：

* ``RPTA_WEB_GDSCTJ``（**股东**口径市场概况，日 4 + 月 319 + 季 85 期）
* ``RPTA_WEB_GGSCTJ``（**高管**口径市场概况，日 4 + 月 245 + 季 85 期）
* 列 ``TDATE,TYPE,SECURITYCODE,NEW,CHG,ZCGFJE,ZCJS,ZCGFSL,JCGFJE,JCJS,JCGFSL,
  GFBDJJE,GFBDJSL``。

**语义破解（页 JS 实测，本工单核心）：**

* ``TYPE`` 为**时间粒度**（页 HTML ``#filter_type_ul``）：``1``=日 / ``2``=月 /
  ``3``=季（非 17.10 留档猜测的「指数类型」）；月/季期 ``TDATE`` 为期初日期
  （月 ``2026-11-01`` / 季 ``2026-12-01``，季表含未结束季的累计）。
* ``SECURITYCODE`` 恒为 ``000300``（沪深300 指数）——``NEW``（指数收盘）/
  ``CHG``（指数涨跌幅，**已是百分数**）为配套行情，非统计对象。
* ``ZCGFJE``/``JCGFJE`` = 增持/减持股份**金额**，单位**元**（页图例「股份金额（万元）」
  为展示单位 zoom:-4）：恒等式 ``GFBDJJE = ZCGFJE − JCGFJE`` 实测成立（高管日
  185477914.51 − 36049031.44 = 149428883.07 ✓；量级合理性：高管月增持合计 10.8 亿 ≈
  近一月增持榜 Top 中国平安 6.37 亿 + 其余 ✓）。后端**元 → 万元**。
* ``ZCGFSL``/``JCGFSL`` = 增持/减持股份**数量**，单位**股**：恒等式
  ``GFBDJSL = ZCGFSL − JCGFSL`` 实测成立（4358110 − 4698613 = −340503 ✓；
  均价互证 185477914 ÷ 4358110 = 42.6 元/股，合理 ✓）。后端**股 → 万股**。
* ``ZCJS``/``JCJS`` = 增持/减持**次数**（整数）。

**与既有 feature 的分工：** ``holder_change_rank``（Phase 17.10，``RPTA_WEB_GDGGLB``/
``GGGGLB``）为**个股排名**；``insider_change_chart``（增减持明细，三所）为逐条明细。
本 feature 为**市场汇总时序**（全市场增持/减持金额·股数·次数按日/月/季），口径互补
不重叠。

**不暴露字段（严守「不确定不擅自改」）：** ``SECURITYCODE``（恒 000300，冗余）、
``TYPE``（与参数重复）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORTS = {"shareholder": ("RPTA_WEB_GDSCTJ", "股东增减持"), "executive": ("RPTA_WEB_GGSCTJ", "高管持股")}
_PERIODS = {"day": ("1", "日"), "month": ("2", "月"), "quarter": ("3", "季")}

_HEADER = (
    "日期 | 增持金额(万元) | 增持次数 | 减持金额(万元) | 减持次数 | 净变动金额(万元) | "
    "增持股数(万股) | 减持股数(万股) | 净变动股数(万股) | 沪深300收盘 | 沪深300涨跌幅(%)"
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
    """元 → 万元。"""
    n = _num(v)
    return "-" if n is None else f"{n / 1e4:.2f}"


def _wan_shares(v) -> str:
    """股 → 万股。"""
    n = _num(v)
    return "-" if n is None else f"{n / 1e4:.2f}"


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 datacenter ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def get_holder_change_summary(
    kind: str = "shareholder", period: str = "day", limit: int = 60
) -> str:
    """股东/高管增减持市场概况（东财 GDSCTJ/GGSCTJ，按期降序）。

    Args:
        kind: ``shareholder`` 股东增减持 / ``executive`` 高管持股（缺省 shareholder）。
        period: ``day`` 日 / ``month`` 月 / ``quarter`` 季（缺省 day）。
        limit: 最多返回期数（缺省 60）。
    """
    kind_key = str(kind or "shareholder").strip().lower()
    report, kind_label = _REPORTS.get(kind_key, _REPORTS["shareholder"])
    period_key = str(period or "day").strip().lower()
    type_code, period_label = _PERIODS.get(period_key, _PERIODS["day"])
    title = f"# 增减持市场概况 | {kind_label} | {period_label}"
    cap = max(1, int(limit))
    try:
        r = default_client.get(
            _URL,
            params={
                "reportName": report,
                "columns": "ALL",
                "filter": f'(TYPE="{type_code}")',
                "pageNumber": 1,
                "pageSize": min(500, cap),
                "sortColumns": "TDATE",
                "sortTypes": "-1",
                "source": "WEB",
                "client": "WEB",
            },
            timeout=25,
        )
        rows = ((r.json().get("result") or {}).get("data")) or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("holder change summary failed: %s", exc)
        return "\n".join(_head(title, f"增减持市场概况-{kind_label}") + ["⚠️ 增减持市场概况接口不可用。"])

    lines = _head(title, f"增减持市场概况-{kind_label}")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r0 in rows[:cap]:
        lines.append(" | ".join([
            _d10(r0.get("TDATE")),
            _wan(r0.get("ZCGFJE")),         # 元 → 万元
            str(r0.get("ZCJS") if r0.get("ZCJS") is not None else "-"),
            _wan(r0.get("JCGFJE")),         # 元 → 万元
            str(r0.get("JCJS") if r0.get("JCJS") is not None else "-"),
            _wan(r0.get("GFBDJJE")),        # 元 → 万元，带符号
            _wan_shares(r0.get("ZCGFSL")),  # 股 → 万股
            _wan_shares(r0.get("JCGFSL")),  # 股 → 万股
            _wan_shares(r0.get("GFBDJSL")), # 股 → 万股，带符号
            _f(r0.get("NEW")),              # 沪深300 收盘
            _f(r0.get("CHG")),              # 已是百分数
        ]))
    return "\n".join(lines)
