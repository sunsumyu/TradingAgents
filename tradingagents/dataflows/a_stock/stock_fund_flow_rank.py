"""个股资金流排名（Phase 17.35）— 东财行情中心 push2 clist 域。

数据源（东财行情中心·资金流向排行，2026-11-14 实测核实 total=5225 与全市场 A 股一致；
页面 ``https://data.eastmoney.com/zjlx/detail.html`` 右侧排名列表）：
``push2.eastmoney.com/api/qt/clist/get``，``fs`` 五板块并集
``m:0+t:6(深主板),m:0+t:13(深中小),m:0+t:80(北交所),m:1+t:2(沪主板),m:1+t:23(科创板)``，
fields ``f12,f13,f14,f2,f3,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87``。

**与既有 feature 的分工：** ``industry_fund_flow``/``concept_fund_flow``（Phase 12.01，
datacenter 报表）为**板块**当日主力净流入排名；``stock_fund_flow_hist``（Phase 17.29，
push2his）为**个股逐日时序**。本 feature 补齐**个股当日排名**（全市场主力/超大单/大单/
中单/小单净流入排行），三者互补不重叠。**Phase 17.08 留档「push2 整机拒连」本轮复测
部分恢复**：域名直连仍不稳定（间歇拒连/系统代理干扰），模块沿用 ``fund_flow_hist`` 的
**IP 直连降级**策略（``47.112.165.11``/``43.144.251.121``，Host 头区分子域）。

**量纲核验（本工单核心，2026-11-14 数值互证）：**

* ``fltt=2`` 下 ``f2``（最新价）单位**元**已为小数（华胜天成 14.3）；``f3``（涨跌幅）
  **已是百分数**（10.0 = +10.00%）。
* 净额字段 ``f62``（主力）/``f66``（超大单）/``f72``（大单）/``f78``（中单）/
  ``f84``（小单）单位**元** → 后端 **÷1e8 转亿元**。恒等式核验（华胜天成）：
  主力 = 超大单 + 大单（1176571171 − 98782352 = 1077788819 ✓）；
  主力 + 中单 + 小单 ≈ 0（1077788819 − 509284896 − 568503920 = −142 元 ≈ 0 ✓）。
* 占比字段 ``f184``（主力净占比）/``f69``/``f75``/``f81``/``f87`` **已是百分数**
  （超大单 46.87% + 大单 −3.94% = 42.93% ≈ 主力 42.94% ✓）。
* ``f13``（市场码 0=深/1=沪）不单独暴露（与代码前缀重复）。
* **排序可靠性**：部分 push2 CDN 节点实测忽略 ``fid``/``po`` 返回默认排序（同参数
  两次请求分别得到 f62 序 / 未排序页）→ 后端**客户端按 fid 重排**兜底，缺失值排尾。

**不暴露字段（严守「不确定不擅自改」）：** ``f204``/``f205``/``f206``（实测恒 "-"，
语义未核实）→ 不暴露。
"""

from __future__ import annotations

import logging
from datetime import datetime

import requests as std_requests

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://push2.eastmoney.com/api/qt/clist/get"
# push2 与 push2his 同为 TLS 指纹敏感的 CDN（见 eastmoney_client.py），域名直连
# 偶发拒连 / 被系统代理干扰时降级 IP 直连（Host 头区分子域）。
_PUSH2_IPS = (
    "47.112.165.11",   # 阿里云
    "43.144.251.121",  # 腾讯云
)
_UT = "b2884a393a59ad64002292a3e90d46a5"
_FS = "m:0+t:6+f:!2,m:0+t:13+f:!2,m:0+t:80+f:!2,m:1+t:2+f:!2,m:1+t:23+f:!2"
_FIELDS = "f12,f14,f2,f3,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87"

_SORT_FIDS = {
    "main": "f62",    # 主力净额
    "super": "f66",   # 超大单净额
    "big": "f72",     # 大单净额
    "mid": "f78",     # 中单净额
    "small": "f84",   # 小单净额
}

_HEADER = (
    "代码 | 名称 | 最新价(元) | 涨跌幅(%) | 主力净流入(亿) | 主力净占比(%) | "
    "超大单净流入(亿) | 超大单净占比(%) | 大单净流入(亿) | 大单净占比(%) | "
    "中单净流入(亿) | 中单净占比(%) | 小单净流入(亿) | 小单净占比(%)"
)


def _num(v):
    if v is None or isinstance(v, bool) or v == "-":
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


def _yi(v, dp: int = 2) -> str:
    """元 → 亿元。"""
    n = _num(v)
    if n is None:
        return "-"
    return f"{n / 1e8:.{dp}f}"


def _head(title: str, source: str) -> list[str]:
    return [
        title,
        f"# Source: 东财 push2 clist ({source})",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]


def _clist_rows(fid: str, po: int, page: int, per_page: int) -> list[dict]:
    """拉一页 clist 排名；域名失败自动 IP 直连降级。"""
    params = {
        "pn": page, "pz": per_page, "po": po, "np": 1,
        "ut": _UT, "fltt": 2, "invt": 2, "fid": fid, "fs": _FS,
        "fields": _FIELDS,
    }
    try:
        r = default_client.get(_URL, params=params, timeout=12)
        diff = ((r.json().get("data") or {}).get("diff")) or []
        if diff:
            return diff
    except Exception as exc:  # noqa: BLE001
        logger.debug("push2 clist via domain failed: %s", exc)
    for ip in _PUSH2_IPS:
        try:
            r = std_requests.get(
                f"https://{ip}/api/qt/clist/get",
                params=params,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Referer": "https://quote.eastmoney.com/",
                    "Host": "push2.eastmoney.com",
                },
                timeout=10,
                verify=False,
            )
            diff = ((r.json().get("data") or {}).get("diff")) or []
            if diff:
                return diff
        except Exception as exc:  # noqa: BLE001
            logger.debug("push2 IP %s failed: %s", ip, exc)
            continue
    return []


def get_stock_fund_flow_rank(sort: str = "main", order: str = "desc", page_size: int = 100) -> str:
    """个股资金流排名（东财 push2 clist，按主力/超大单/大单/中单/小单净额排序）。

    Args:
        sort: ``main``/``super``/``big``/``mid``/``small``（缺省 main 主力净额）。
        order: ``desc`` 净流入最多在前 / ``asc`` 净流出最多在前（缺省 desc）。
        page_size: 最多返回行数（缺省 100，上限 500，自动翻页）。
    """
    fid = _SORT_FIDS.get(str(sort or "main").strip(), _SORT_FIDS["main"])
    po = 0 if str(order or "desc").strip().lower() == "asc" else 1
    cap = min(500, max(1, int(page_size)))
    title = f"# 个股资金流排名 | {'净流出' if po == 0 else '净流入'} | {_SORT_FIDS.get(str(sort or 'main').strip(), 'f62')}"

    rows: list[dict] = []
    page = 1
    while len(rows) < cap:
        batch = _clist_rows(fid, po, page, min(100, cap - len(rows)))
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    rows = rows[:cap]

    # 客户端排序兜底：部分 push2 CDN 节点实测会忽略 fid/po 返回默认排序
    # （2026-11-15 同参数两次请求分别得到 f62 序 / 未排序页），本地按 fid 值
    # 重排保证输出确定性；缺失值（停牌等）排尾。
    def missing_tail(r0):
        return (_num(r0.get(fid)) is None)
    rows.sort(key=lambda r0: _num(r0.get(fid)) if _num(r0.get(fid)) is not None else 0.0,
              reverse=(po == 1))
    rows.sort(key=missing_tail)

    if not rows:
        return "\n".join(_head(title, "个股资金流排名") + ["⚠️ 个股资金流排名接口不可用。"])

    lines = _head(title, "个股资金流排名")
    lines.append(_HEADER)
    for r0 in rows:
        lines.append(" | ".join([
            str(r0.get("f12") or "-"),
            str(r0.get("f14") or "-"),
            _f(r0.get("f2")),       # 元
            _f(r0.get("f3")),       # 已是百分数
            _yi(r0.get("f62")),     # 元 → 亿
            _f(r0.get("f184")),     # 已是百分数
            _yi(r0.get("f66")),
            _f(r0.get("f69")),
            _yi(r0.get("f72")),
            _f(r0.get("f75")),
            _yi(r0.get("f78")),
            _f(r0.get("f81")),
            _yi(r0.get("f84")),
            _f(r0.get("f87")),
        ]))
    return "\n".join(lines)
