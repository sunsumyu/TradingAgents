"""宏观·成品油价格（Phase 17.30）— 东财数据中心 cjsj 域（全国油价）。

数据源（东财数据中心·经济数据，2026-10-04 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/oil_default.html``（页 JS
  ``cjsj/cn/oil_default.js``）：
  ``RPTA_WEB_YJ_BD``（发改委成品油调价**历史**，330 行），列
  ``DIM_DATE,VALUE,CY_JG,QY_FD,CY_FD``。
* 页面 ``https://data.eastmoney.com/cjsj/oil_default.html``（同页，各省油价表）：
  ``RPTA_WEB_YJ_JH``（各省成品油**最新**零售价，7239 行 = 调价次数 × 31 省），列
  ``DIM_ID,DIM_DATE,CITYNAME,V0,V95,V92,V89,ZDE0,ZDE92,ZDE95,ZDE89,
  QE0,QE92,QE95,QE89,FIRST_LETTER``。

**与既有宏观 feature 的分工：** ``macro_cpi``（akshare 国家统计局）为居民消费价格
总量；``macro_goods_index``（Phase 17.25）为企业商品价格指数（厂商端）；本模块为
**成品油（汽油/柴油）零售与调价**（能源价格，居民/工业成本端），口径互补不重叠。

**量纲核验（本工单核心，2026-10-04 数值互证）：**

* 调价历史 ``VALUE``（汽油）/``CY_JG``（柴油）单位**元/吨**（2026-09-25 汽油 9960、
  柴油 8890 ✓）；``QY_FD``（汽油涨跌）/``CY_FD``（柴油涨跌）单位**元/吨**，带符号
  （2026-09-25 汽油 +395、柴油 +385；2026-08-15 汽油 -230 ✓）。页 JS
  ``fieldfmt(v.VALUE, {smart:true})`` 无 zoom → 原值。
* 各省油价 ``V89``/``V92``/``V95``（89#/92#/95# 汽油）与 ``V0``（0# 柴油）单位
  **元/升**（2026-09-25 安徽 92# 8.55、95# 9.14、0# 8.34 ✓）；``ZDE89``/``ZDE92``/
  ``ZDE95``/``ZDE0`` 为**涨跌**（元/升），``QE89``/``QE92``/``QE95``/``QE0`` 为**前值**
  （元/升）；恒等式 ``ZDE = V − QE`` 实测成立（安徽 92#: 8.55 − 8.24 = 0.31 ✓）。
  最新一期恰 31 省（filter ``DIM_DATE='2026-09-25'`` → count=31 ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``DIM_ID``（内部维度 ID，非业务字段）、
``FIRST_LETTER``（拼音首字母，仅用于前端排序，本模块以之排序后不再输出）、``QE*``
（前值，可由现价 − 涨跌还原，避免与 ``V*``/``ZDE*`` 冗余）→ 均不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_OIL_ADJUST = "RPTA_WEB_YJ_BD"
_OIL_PRICE = "RPTA_WEB_YJ_JH"

_ADJUST_HEADER = "调价日期 | 汽油(元/吨) | 汽油涨跌(元/吨) | 柴油(元/吨) | 柴油涨跌(元/吨)"
_PRICE_HEADER = (
    "调价日 | 省份 | 89#汽油(元/升) | 涨跌(元/升) | 92#汽油(元/升) | 涨跌(元/升) | "
    "95#汽油(元/升) | 涨跌(元/升) | 0#柴油(元/升) | 涨跌(元/升)"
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


def get_macro_oil_price(date: str = "", limit: int = 40) -> str:
    """全国各省成品油零售价（东财 RPTA_WEB_YJ_JH，元/升）。

    Args:
        date: 调价日 ``YYYY-MM-DD``；缺省取**最新一期**（31 省全量）。
        limit: 最多返回行数（缺省 40 ≥ 最新一期 31 省）。
    """
    title = "# 全国各省成品油零售价"
    cap = max(1, int(limit))
    target = str(date or "").strip()
    cols = (
        "DIM_DATE,CITYNAME,V89,ZDE89,V92,ZDE92,V95,ZDE95,V0,ZDE0,FIRST_LETTER"
    )
    try:
        if not target:
            probe = _fetch(
                _OIL_PRICE,
                columns="DIM_DATE",
                filter_str="",
                sort_col="DIM_DATE",
                sort_type="-1",
                cap=1,
            )
            if not probe:
                rows = []
            else:
                target = _d10(probe[0].get("DIM_DATE"))
                rows = _fetch(
                    _OIL_PRICE,
                    columns=cols,
                    filter_str=f"(DIM_DATE='{target}')" if target and target != "-" else "",
                    sort_col="FIRST_LETTER",
                    sort_type="1",
                    cap=cap,
                )
        else:
            rows = _fetch(
                _OIL_PRICE,
                columns=cols,
                filter_str=f"(DIM_DATE='{target}')",
                sort_col="FIRST_LETTER",
                sort_type="1",
                cap=cap,
            )
        rows.sort(key=lambda r: (str(r.get("FIRST_LETTER") or ""), str(r.get("CITYNAME") or "")))
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro oil price failed: %s", exc)
        return "\n".join(_head(title, "全国各省成品油零售价") + ["⚠️ 全国油价接口不可用。"])

    lines = _head(title, "全国各省成品油零售价")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_PRICE_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("DIM_DATE")),          # 调价日
            str(r.get("CITYNAME") or "-"),    # 省份
            _f(r.get("V89")),                 # 89#汽油 元/升
            _f(r.get("ZDE89")),               # 涨跌 元/升
            _f(r.get("V92")),
            _f(r.get("ZDE92")),
            _f(r.get("V95")),
            _f(r.get("ZDE95")),
            _f(r.get("V0")),                  # 0#柴油 元/升
            _f(r.get("ZDE0")),
        ]))
    return "\n".join(lines)


def get_macro_oil_adjust(limit: int = 36) -> str:
    """发改委成品油调价历史（东财 RPTA_WEB_YJ_BD，元/吨）。

    Args:
        limit: 最多返回调价次数（缺省 36，按调价日降序）。
    """
    title = "# 成品油调价历史"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _OIL_ADJUST,
            columns="DIM_DATE,VALUE,QY_FD,CY_JG,CY_FD",
            filter_str="",
            sort_col="DIM_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro oil adjust failed: %s", exc)
        return "\n".join(_head(title, "成品油调价历史") + ["⚠️ 成品油调价接口不可用。"])

    lines = _head(title, "成品油调价历史")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_ADJUST_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("DIM_DATE")),   # 调价日
            _f(r.get("VALUE")),        # 汽油 元/吨
            _f(r.get("QY_FD")),        # 汽油涨跌 元/吨
            _f(r.get("CY_JG")),        # 柴油 元/吨
            _f(r.get("CY_FD")),        # 柴油涨跌 元/吨
        ]))
    return "\n".join(lines)
