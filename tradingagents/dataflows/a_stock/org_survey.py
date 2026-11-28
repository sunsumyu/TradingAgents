"""机构调研明细（Phase 17.20）— 东财数据中心 jgdy 域（RPT_ORG_SURVEY）。

数据源（东财数据中心·机构调研/调研详细，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/jgdy/xx.html``（页 JS ``jgdy/xx.js``）：
  ``RPT_ORG_SURVEY``（机构调研明细，**每机构每场次一行**，2666956 行），页 JS 取
  ``filter=(IS_SOURCE="1")`` + 近三年 ``NOTICE_DATE`` 窗口，按 ``NOTICE_DATE`` 降序，
  列 ``SECURITY_CODE,SECURITY_NAME_ABBR,NOTICE_DATE,RECEIVE_START_DATE,RECEIVE_OBJECT,
  RECEIVE_PLACE,RECEIVE_WAY_EXPLAIN,INVESTIGATORS,RECEPTIONIST,ORG_TYPE``。
  **与既有 ``survey_interaction``（``RPT_ORG_SURVEYNEW`` 按股票聚合统计）分工**：
  本模块为逐机构明细行，口径互补不重叠。

**字段语义（2026-10-03 逐行核实）：**

* ``RECEIVE_OBJECT`` = **调研机构/对象**（机构行为 ``ClearBridge Investment``/``高观投资``/
  ``富达基金``；业绩说明会行为 ``投资者``）；``ORG_NAME`` 为**被调研上市公司全称**
  （与简称冗余）→ 不暴露。
* ``RECEIVE_OBJECT_TYPE``：``001`` = 机构调研 / ``003`` = 业绩说明会（投资者）——
  实测 2026-09 窗口 60 行分布 001:57 / 003:3；**镜像页面不过滤该字段**，两种记录均展示
  （003 行 ``ORG_TYPE`` 为空自然显示 ``-``）。
* ``ORG_TYPE`` = **调研机构类型**文字（投资公司/基金管理公司/保险资产管理公司/外资银行/
  资产管理公司/其它；部分机构行为空）。
* ``NOTICE_DATE`` = 公告日期（ISO）；``RECEIVE_START_DATE`` = 调研日期（ISO）。
* ``RECEIVE_WAY_EXPLAIN`` = 接待方式（如 ``电话会议``/``特定对象调研``）、
  ``RECEIVE_PLACE`` = 接待地点、``INVESTIGATORS`` = 调研人员（姓名列表）、
  ``RECEPTIONIST`` = 接待人员 —— 均为文本。

**量纲核验：** 本表无金额/比例数值字段（纯事实型明细），无需换算；长文本字段
（调研人员/接待地点）后端做 ``|``/换行清洗以防破坏 markdown 表格结构。

**不暴露字段（严守「不确定不擅自改」）：** ``ORG_NAME``（被调研公司全称，与简称冗余）、
``RECEIVE_TIME_EXPLAIN``/``RECEIVE_END_DATE``/``END_DATE``（场次辅助，页面未展示）、
``REMARK``（调研内容全文，数千字长文本）、``NUM``/``SUM``（口径未核实）、``CONTENT``/
``URL``/``FILE_EXTENSION``/``IS_MAX_REPORT``/``SOURCE``/``RECEIVE_WAY``/``OBJECT_CODE``/
``ORG_CODE``/``ORG_TYPE_CODE``/``IS_QFII``/``NUMBERNEW``/``EUTIME``/``SECUCODE``/
``TRADE_MARKET_CODE``/``SECURITY_TYPE_CODE``/``LISTING_STATE`` 等技术/未核实字段 → 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_REPORT = "RPT_ORG_SURVEY"

_HEADER = (
    "代码 | 简称 | 调研机构 | 机构类型 | 调研日期 | 公告日期 | 接待方式 | 接待地点"
)


def _d10(v) -> str:
    s = str(v or "").strip()
    return s[:10] if s else "-"


def _txt(v) -> str:
    """文本单元格：空 → ``-``；清洗 ``|``/换行以防破坏 markdown 表格。"""
    t = str(v).strip() if v not in (None, "") else ""
    if not t:
        return "-"
    return t.replace("|", "/").replace("\r", " ").replace("\n", " ")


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


def get_org_survey(
    start_date: str = "", end_date: str = "", page_size: int = 100
) -> str:
    """机构调研明细（东财 RPT_ORG_SURVEY，每机构每场次一行）。

    Args:
        start_date: 公告起始 ``YYYY-MM-DD``；空 → 近 90 天。
        end_date: 公告截止 ``YYYY-MM-DD``；空 → 不限。
        page_size: 最多返回行数（默认 100，按公告日期降序）。
    """
    title = "# 机构调研明细"
    sd = str(start_date or "").strip()
    if not sd:
        sd = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
    ed = str(end_date or "").strip()
    cap = max(1, int(page_size))

    filter_str = f'(IS_SOURCE="1")(NOTICE_DATE>=\'{sd}\')'
    if ed:
        filter_str += f"(NOTICE_DATE<='{ed}')"
    try:
        rows = _fetch(
            _REPORT,
            filter_str=filter_str,
            columns=(
                "SECURITY_CODE,SECURITY_NAME_ABBR,RECEIVE_OBJECT,ORG_TYPE,"
                "RECEIVE_START_DATE,NOTICE_DATE,RECEIVE_WAY_EXPLAIN,RECEIVE_PLACE"
            ),
            sort_col="NOTICE_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("org survey failed: %s", exc)
        return "\n".join(_head(title, "机构调研明细") + ["⚠️ 机构调研明细接口不可用。"])

    span = f"{sd}~{ed}" if ed else f"{sd} 起"
    title = f"{title} | {span}"
    lines = _head(title, "机构调研明细")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _txt(r.get("SECURITY_CODE")),
            _txt(r.get("SECURITY_NAME_ABBR")),
            _txt(r.get("RECEIVE_OBJECT")),        # 调研机构/对象
            _txt(r.get("ORG_TYPE")),              # 调研机构类型
            _d10(r.get("RECEIVE_START_DATE")),    # 调研日期
            _d10(r.get("NOTICE_DATE")),           # 公告日期
            _txt(r.get("RECEIVE_WAY_EXPLAIN")),   # 接待方式
            _txt(r.get("RECEIVE_PLACE")),         # 接待地点
        ]))
    return "\n".join(lines)
