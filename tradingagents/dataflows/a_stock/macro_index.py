"""宏观·景气与价格指数（Phase 17.25）— 东财数据中心 cjsj 域。

数据源（东财数据中心·经济数据，2026-10-03 实测核实 code=0）：

* 页面 ``https://data.eastmoney.com/cjsj/qyjqzs.html``（页 JS ``cjsj/cn/qyjqzs.js``）：
  ``RPT_ECONOMY_BOOM_INDEX``（企业景气指数**季度**，86 行），列
  ``REPORT_DATE,TIME,BOOM_INDEX,FAITH_INDEX,BOOM_INDEX_SAME,BOOM_INDEX_SEQUENTIAL,
  FAITH_INDEX_SAME,FAITH_INDEX_SEQUENTIAL``。
* 页面 ``https://data.eastmoney.com/cjsj/xfzxx.html``（页 JS ``cjsj/cn/xfzxx.js``）：
  ``RPT_ECONOMY_FAITH_INDEX``（消费者信心指数**月度**，236 行），列
  ``REPORT_DATE,TIME,CONSUMERS_FAITH_INDEX,FAITH_INDEX_SAME,FAITH_INDEX_SEQUENTIAL,
  CONSUMERS_ASTIS_INDEX,ASTIS_INDEX_SAME,ASTIS_INDEX_SEQUENTIAL,CONSUMERS_EXPECT_INDEX,
  EXPECT_INDEX_SAME,EXPECT_INDEX_SEQUENTIAL``。
* 页面 ``https://data.eastmoney.com/cjsj/qyspjg.html``（页 JS ``cjsj/cn/qyspjg.js``）：
  ``RPT_ECONOMY_GOODS_INDEX``（企业商品价格指数**月度**，260 行），列
  ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_SEQUENTIAL,FARM_BASE,FARM_BASE_SAME,
  FARM_BASE_SEQUENTIAL,MINERAL_BASE,MINERAL_BASE_SAME,MINERAL_BASE_SEQUENTIAL,
  ENERGY_BASE,ENERGY_BASE_SAME,ENERGY_BASE_SEQUENTIAL``。
* 页面 ``https://data.eastmoney.com/cjsj/ppi.html``（页 JS ``cjsj/cn/ppi.js``，
  Phase 17.34 追加）：``RPT_ECONOMY_PPI``（工业生产者出厂价格指数**月度**，250 行），
  显式选列 ``REPORT_DATE,TIME,BASE,BASE_SAME,BASE_ACCUMULATE``；表头（页 JS）
  月份 / 当月 / 当月同比增长 / 累计。

**与既有宏观 feature 的分工：** ``macro_gdp``/``macro_cpi``/``macro_pmi`` 为总量/物价/景气
（PMI = 采购经理指数，akshare 国家统计局）；``macro_rrr``/``macro_credit``/``macro_supply``
为货币/信贷/流动性；``macro_retail``/``macro_industrial``/``macro_investment`` 为实体需求/产出；
``macro_customs``/``macro_reserves`` 为外部均衡；``macro_fiscal_income``/``macro_tax`` 为财政收支。
本模块补齐**景气与信心/价格指数**（企业景气 / 消费者信心 / 企业商品价格），与 PMI/CPI 口径互补不重叠。

**量纲核验（本工单核心，2026-10-03 数值互证）：**

* 企业景气 ``BOOM_INDEX`` 单位**指数点**（页 JS ``fieldfmt({num:2, omit:false, trim:true})`` 无 zoom；
  2026Q2 109.5 ✓）；``BOOM_INDEX_SAME``（同比）/``BOOM_INDEX_SEQUENTIAL``（环比）**已是百分数**
  （页 JS ``fieldfmt({showcolor:true, fix:'%'})`` 无 zoom；2026Q2 同比 9.5% / 环比 0.2% =
  109.5÷109.3−1 ✓）。**同表 ``FAITH_INDEX`` 系列实测恒为 NULL（页面已废弃该列）→ 不暴露**。
* 消费者信心 ``CONSUMERS_FAITH_INDEX``（信心）/``CONSUMERS_ASTIS_INDEX``（满意）/
  ``CONSUMERS_EXPECT_INDEX``（预期）单位**指数点**（页 JS ``fieldfmt({num:2, omit:false})`` 无 zoom；
  2026-08 信心 89.5 / 满意 88.4 / 预期 90.3 ✓）；各 ``*_SAME``（同比）/``*_SEQUENTIAL``（环比）
  **已是百分数**（页 JS ``fix:'%'``；信心环比 0.33632287 = 89.5÷89.2−1 ✓）。
* 企业商品价格 ``BASE``（总指数）/``FARM_BASE``（农产品）/``MINERAL_BASE``（矿产品）/
  ``ENERGY_BASE``（能源）单位**指数点**（页 JS ``fieldfmt({num:2, omit:false, trim:false})`` 无 zoom；
  2026-08 总 102.7 / 农产品 96.0 / 矿产品 109.0 / 能源 105.7 ✓）；各 ``*_SAME``（同比）/
  ``*_SEQUENTIAL``（环比）**已是百分数**（页 JS ``fix:'%'``；总指数环比 0.48923679 =
  102.7÷102.2−1 ✓）。
* PPI（Phase 17.34）``BASE``（当月指数）/``BASE_ACCUMULATE``（累计指数）单位**指数点**
  （页 JS ``fieldfmt({num:2, omit:false, trim:true})`` 无 zoom；2026-10 当月 105.7 /
  累计 102.7 ✓）；``BASE_SAME``（当月同比增长）**已是百分数**（页 JS ``fix:'%'`` 无 zoom；
  2026-10 同比 5.7 = 105.7−100 ✓，2006-01 3.05 = 103.1−100 ✓）。**注意**：国家统计局
  口径同比/环比均为指数（上年同月=100），与 70 城房价指数同款（见 macro_house）。

**不暴露字段（严守「不确定不擅自改」）：** ``TIME``（中文月份/季度文本，与 ISO ``REPORT_DATE``
重复）→ 不暴露；企业景气表 ``FAITH_INDEX`` 系列（实测恒 NULL，页面已废弃）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_BOOM = "RPT_ECONOMY_BOOM_INDEX"
_FAITH = "RPT_ECONOMY_FAITH_INDEX"
_GOODS = "RPT_ECONOMY_GOODS_INDEX"

_BOOM_HEADER = "季度 | 企业景气指数 | 同比(%) | 环比(%)"
_FAITH_HEADER = (
    "月份 | 消费者信心指数 | 同比(%) | 环比(%) | 消费者满意指数 | 同比(%) | 环比(%) | "
    "消费者预期指数 | 同比(%) | 环比(%)"
)
_GOODS_HEADER = (
    "月份 | 总指数 | 同比(%) | 环比(%) | 农产品 | 同比(%) | 环比(%) | "
    "矿产品 | 同比(%) | 环比(%) | 能源 | 同比(%) | 环比(%)"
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


def get_macro_boom_index(limit: int = 24) -> str:
    """企业景气指数季度（东财 RPT_ECONOMY_BOOM_INDEX）。

    Args:
        limit: 最多返回季度数（默认 24，按报告期降序）。
    """
    title = "# 企业景气指数"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _BOOM,
            columns="REPORT_DATE,BOOM_INDEX,BOOM_INDEX_SAME,BOOM_INDEX_SEQUENTIAL",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro boom index failed: %s", exc)
        return "\n".join(_head(title, "企业景气指数") + ["⚠️ 企业景气指数接口不可用。"])

    lines = _head(title, "企业景气指数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_BOOM_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _quarter(r.get("REPORT_DATE")),          # YYYY-Qn
            _f(r.get("BOOM_INDEX")),                 # 指数点
            _f(r.get("BOOM_INDEX_SAME")),            # 已是百分数
            _f(r.get("BOOM_INDEX_SEQUENTIAL")),
        ]))
    return "\n".join(lines)


def get_macro_consumer_confidence(limit: int = 36) -> str:
    """消费者信心指数月度（东财 RPT_ECONOMY_FAITH_INDEX）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 消费者信心指数"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _FAITH,
            columns=(
                "REPORT_DATE,CONSUMERS_FAITH_INDEX,FAITH_INDEX_SAME,FAITH_INDEX_SEQUENTIAL,"
                "CONSUMERS_ASTIS_INDEX,ASTIS_INDEX_SAME,ASTIS_INDEX_SEQUENTIAL,"
                "CONSUMERS_EXPECT_INDEX,EXPECT_INDEX_SAME,EXPECT_INDEX_SEQUENTIAL"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro consumer confidence failed: %s", exc)
        return "\n".join(_head(title, "消费者信心指数") + ["⚠️ 消费者信心指数接口不可用。"])

    lines = _head(title, "消费者信心指数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_FAITH_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],              # YYYY-MM
            _f(r.get("CONSUMERS_FAITH_INDEX")),          # 指数点
            _f(r.get("FAITH_INDEX_SAME")),               # 已是百分数
            _f(r.get("FAITH_INDEX_SEQUENTIAL")),
            _f(r.get("CONSUMERS_ASTIS_INDEX")),
            _f(r.get("ASTIS_INDEX_SAME")),
            _f(r.get("ASTIS_INDEX_SEQUENTIAL")),
            _f(r.get("CONSUMERS_EXPECT_INDEX")),
            _f(r.get("EXPECT_INDEX_SAME")),
            _f(r.get("EXPECT_INDEX_SEQUENTIAL")),
        ]))
    return "\n".join(lines)


def get_macro_goods_index(limit: int = 36) -> str:
    """企业商品价格指数月度（东财 RPT_ECONOMY_GOODS_INDEX）。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 企业商品价格指数"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _GOODS,
            columns=(
                "REPORT_DATE,BASE,BASE_SAME,BASE_SEQUENTIAL,FARM_BASE,FARM_BASE_SAME,"
                "FARM_BASE_SEQUENTIAL,MINERAL_BASE,MINERAL_BASE_SAME,MINERAL_BASE_SEQUENTIAL,"
                "ENERGY_BASE,ENERGY_BASE_SAME,ENERGY_BASE_SEQUENTIAL"
            ),
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro goods index failed: %s", exc)
        return "\n".join(_head(title, "企业商品价格指数") + ["⚠️ 企业商品价格指数接口不可用。"])

    lines = _head(title, "企业商品价格指数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_GOODS_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],              # YYYY-MM
            _f(r.get("BASE")),                           # 指数点
            _f(r.get("BASE_SAME")),                      # 已是百分数
            _f(r.get("BASE_SEQUENTIAL")),
            _f(r.get("FARM_BASE")),
            _f(r.get("FARM_BASE_SAME")),
            _f(r.get("FARM_BASE_SEQUENTIAL")),
            _f(r.get("MINERAL_BASE")),
            _f(r.get("MINERAL_BASE_SAME")),
            _f(r.get("MINERAL_BASE_SEQUENTIAL")),
            _f(r.get("ENERGY_BASE")),
            _f(r.get("ENERGY_BASE_SAME")),
            _f(r.get("ENERGY_BASE_SEQUENTIAL")),
        ]))
    return "\n".join(lines)


_PPI = "RPT_ECONOMY_PPI"
# 页面 https://data.eastmoney.com/cjsj/ppi.html（页 JS cjsj/cn/ppi.js）：
# RPT_ECONOMY_PPI（工业生产者出厂价格指数月度，250 行），显式选列
# REPORT_DATE,TIME,BASE,BASE_SAME,BASE_ACCUMULATE。
# 表头（页 JS）：月份 / 当月 / 当月同比增长 / 累计。
_PPI_HEADER = "月份 | PPI 当月指数(上年同月=100) | 当月同比增长(%) | 累计指数(上年同期=100)"


def get_macro_ppi(limit: int = 36) -> str:
    """工业生产者出厂价格指数（PPI）月度（东财 RPT_ECONOMY_PPI）。

    与 ``macro_goods_index``（央行口径企业商品价格指数，厂商端）互补；本表为国家
    统计局 PPI，居民端工业品出厂价格。口径互补不重叠。

    Args:
        limit: 最多返回月数（默认 36，按月份降序）。
    """
    title = "# 工业生产者出厂价格指数(PPI)"
    cap = max(1, int(limit))
    try:
        rows = _fetch(
            _PPI,
            columns="REPORT_DATE,BASE,BASE_SAME,BASE_ACCUMULATE",
            sort_col="REPORT_DATE",
            sort_type="-1",
            cap=cap,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("macro ppi failed: %s", exc)
        return "\n".join(_head(title, "工业生产者出厂价格指数") + ["⚠️ PPI 接口不可用。"])

    lines = _head(title, "工业生产者出厂价格指数")
    if not rows:
        lines.append("⚠️ 无数据。")
        return "\n".join(lines)
    lines.append(_PPI_HEADER)
    for r in rows:
        lines.append(" | ".join([
            _d10(r.get("REPORT_DATE"))[:7],              # YYYY-MM
            _f(r.get("BASE")),                           # 指数点（上年同月=100）
            _f(r.get("BASE_SAME")),                      # 已是百分数（页 JS fix:'%'）
            _f(r.get("BASE_ACCUMULATE")),                # 累计指数（上年同期=100）
        ]))
    return "\n".join(lines)
