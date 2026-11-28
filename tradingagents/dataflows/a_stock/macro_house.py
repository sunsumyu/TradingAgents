"""宏观·房价指数（Phase 17.27）— 东财数据中心 cjsj 域（70 城房价）。

数据源（东财数据中心·经济数据，2026-10-04 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/newhouse.html``（页 JS ``cjsj/cn/newhouse.js``）：
  ``RPT_ECONOMY_HOUSE_PRICE``（国家统计局 70 城住宅销售价格指数**月度 × 城市**，13160 行
  ≈ 188 月 × 70 城），列 ``REPORT_DATE,CITY,FIRST_COMHOUSE_SAME,FIRST_COMHOUSE_SEQUENTIAL,
  FIRST_COMHOUSE_BASE,SECOND_HOUSE_SAME,SECOND_HOUSE_SEQUENTIAL,SECOND_HOUSE_BASE,
  REPORT_DAY``。

**与既有宏观 feature 的分工：** ``macro_goods_index``（Phase 17.25）为企业商品价格指数
（PBoC 口径，厂商端）；本模块为**国家统计局 70 城住宅销售价格指数**（居民端房地产价格），
口径互补不重叠。

**量纲核验（本工单核心，2026-10-04 数值互证）：**

* ``*_SAME``（同比）/``*_SEQUENTIAL``（环比）均为**指数**（非百分数）：国家统计局口径
  同比 = 上年同月=100、环比 = 上月=100（页 JS ``fieldfmt({num:2, omit:false, trim:true})``
  无 zoom、无 ``fix:'%'`` → 按**指数值**原样展示；2026-08 北京新房同比指数 97.7（-2.3%）、
  环比指数 99.8（-0.2%）、上海同比指数 103（+3.0%）✓）。
* ``FIRST_COMHOUSE_*`` = **新建商品住宅**；``SECOND_HOUSE_*`` = **二手住宅**。
* 一个月恰 70 行（filter ``REPORT_DATE='2026-08-01'`` → count=70 ✓）。

**不暴露字段（严守「不确定不擅自改」）：** ``FIRST_COMHOUSE_BASE``/``SECOND_HOUSE_BASE``/
``FIRST_HOUSE_*``（2026-08 实测恒 NULL，页面未展示）→ 不暴露；``REPORT_DAY``
（中文日期文本，与 ISO ``REPORT_DATE`` 重复）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_HOUSE = "RPT_ECONOMY_HOUSE_PRICE"

_HOUSE_HEADER = (
    "月份 | 城市 | 新房同比指数 | 新房环比指数 | 二手房同比指数 | 二手房环比指数"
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


def get_macro_house_price(month: str = "", limit: int = 70) -> str:
    """70 城住宅销售价格指数月度（东财 RPT_ECONOMY_HOUSE_PRICE，指数口径）。

    Args:
        month: 报告期 ``YYYY-MM``；缺省取**最新一期**（70 城全量）。
        limit: 最多返回行数（缺省 70 = 最新一期全量；跨期时按城市名排序）。
    """
    title = "# 70城住宅销售价格指数"
    cap = max(1, int(limit))
    target = str(month or "").strip()
    try:
        if not target:
            probe = _fetch(
                _HOUSE,
                columns="REPORT_DATE",
                filter_str="",
                sort_col="REPORT_DATE",
                sort_type="-1",
                cap=1,
            )
            if not probe:
                rows = []
            else:
                target = str(probe[0].get("REPORT_DATE") or "")[:10]
                rows = _fetch(
                    _HOUSE,
                    columns=(
                        "REPORT_DATE,CITY,FIRST_COMHOUSE_SAME,FIRST_COMHOUSE_SEQUENTIAL,"
                        "SECOND_HOUSE_SAME,SECOND_HOUSE_SEQUENTIAL"
                    ),
                    filter_str=f"(REPORT_DATE='{target}')" if target else "",
                    sort_col="CITY",
                    sort_type="1",
                    cap=cap,
                )
        else:
            target = f"{target}-01" if len(target) == 7 else target[:10]
            rows = _fetch(
                _HOUSE,
                columns=(
                    "REPORT_DATE,CITY,FIRST_COMHOUSE_SAME,FIRST_COMHOUSE_SEQUENTIAL,"
                    "SECOND_HOUSE_SAME,SECOND_HOUSE_SEQUENTIAL"
                ),
                filter_str=f"(REPORT_DATE='{target}')",
                sort_col="CITY",
                sort_type="1",
                cap=cap,
            )
        rows.sort(key=lambda r: str(r.get("CITY") or ""))
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro house price failed: %s", exc)
        return "\n".join(_head(title, "70城住宅销售价格指数") + ["⚠️ 70城房价指数接口不可用。"])

    lines = _head(title, "70城住宅销售价格指数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HOUSE_HEADER)
    for r in rows:
        lines.append(" | ".join([
            str(r.get("REPORT_DATE") or "-")[:7],        # YYYY-MM
            str(r.get("CITY") or "-"),                   # 城市
            _f(r.get("FIRST_COMHOUSE_SAME")),            # 指数（上年同月=100）
            _f(r.get("FIRST_COMHOUSE_SEQUENTIAL")),      # 指数（上月=100）
            _f(r.get("SECOND_HOUSE_SAME")),
            _f(r.get("SECOND_HOUSE_SEQUENTIAL")),
        ]))
    return "\n".join(lines)
