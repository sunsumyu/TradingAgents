"""核心题材（Phase 17.05）— 东财 F10 所属板块 + 核心题材。

数据源（东财 F10，2026-10-02 实测核实 code=200，与 datacenter 报表不同源）：

* ``https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/PageAjax?code=SH600519``
  返回 JSON：``ssbk``（所属板块，含板块名/精准匹配/排名）+ ``hxtc``（核心题材，
  含题材名/分类/要点内容）。

已核验字段（2026-10-02 实测，600519：ssbk 28 条 / hxtc 8 条）：

* ``ssbk``：``BOARD_NAME``（板块名）/ ``IS_PRECISE``（精准匹配 "0"/"1"/null）/
  ``BOARD_RANK``（板块排名）。
* ``hxtc``：``KEYWORD``（题材名，如 经营范围/主营业务/题材要点）/
  ``KEY_CLASSIF``（分类）/ ``MAINPOINT_CONTENT``（要点内容，可数百字——
  本模块截断至 120 字符保证表格可读，完整内容以 F10 原文为准）。
* ``code`` 参数需交易所前缀：6 开头 → SH，0/3 开头 → SZ，4/8/9 开头 → BJ。
* 板块/题材低频变化 → TTL 86400。
"""

from __future__ import annotations

import logging
from datetime import datetime

from .http_client import default_client

logger = logging.getLogger(__name__)

_URL = "https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/PageAjax"

_CONTENT_MAX = 120


def _exchange_code(ticker: str) -> str:
    """6 位代码 → 带交易所前缀（SH/SZ/BJ）。"""
    t = str(ticker or "").strip()
    if not t:
        return ""
    if t.upper().startswith(("SH", "SZ", "BJ")):
        return t.upper()
    head = t[0]
    if head in ("6",):
        return f"SH{t}"
    if head in ("0", "3"):
        return f"SZ{t}"
    return f"BJ{t}"  # 4/8/9 开头（北交所/新三板）


def _clip(v) -> str:
    """长文本截断（表格可读性）；空 → ``-``。"""
    s = str(v) if v not in (None, "") else "-"
    s = s.replace("\r", "").replace("\n", " ")
    return s if len(s) <= _CONTENT_MAX else s[:_CONTENT_MAX] + "…"


def _clean(v) -> str:
    return str(v) if v not in (None, "") else "-"


def get_core_themes(ticker: str) -> str:
    """个股核心题材 + 所属板块（东财 F10 CoreConception）。

    Args:
        ticker: 个股代码（6 位，必填——题材为纯个股数据）。

    Returns:
        Markdown 双节表（供 ``_parse_core_themes`` 按节解析）。
    """
    code = _exchange_code(ticker)
    t = str(ticker or "").strip()
    if not code or not t:
        return "# 核心题材 | 暂无数据\n\n⚠️ 需指定个股代码。"
    try:
        r = default_client.get(_URL, params={"code": code}, timeout=20)
        d = r.json()
    except Exception as exc:  # noqa: BLE001 — 网络异常降级为空
        logger.warning("core themes fetch failed for %s: %s", t, exc)
        return f"# 核心题材 | {t} | 暂无数据\n\n⚠️ F10 接口不可用。"

    ssbk = d.get("ssbk") or []
    hxtc = d.get("hxtc") or []
    if not ssbk and not hxtc:
        return f"# 核心题材 | {t} | 暂无数据\n\n⚠️ F10 无题材数据。"

    lines: list[str] = [
        f"# 核心题材 | {t}",
        "# Source: 东财 F10 CoreConception",
        f"# Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    if ssbk:
        lines.append("## 所属板块")
        lines.append("板块 | 精准匹配 | 板块排名")
        for b in ssbk:
            precise = b.get("IS_PRECISE")
            precise_s = "是" if str(precise) == "1" else "否"
            lines.append(" | ".join([
                _clean(b.get("BOARD_NAME")),
                precise_s,
                _clean(b.get("BOARD_RANK")),
            ]))
        lines.append("")
    if hxtc:
        lines.append("## 核心题材")
        lines.append("题材 | 分类 | 内容")
        for h in hxtc:
            lines.append(" | ".join([
                _clean(h.get("KEYWORD")),
                _clean(h.get("KEY_CLASSIF")),
                _clip(h.get("MAINPOINT_CONTENT")),
            ]))
    return "\n".join(lines)
