"""港股 / 美股行情列表 API。

GET /api/global-quotes — 港股（约 1.7 万只，板块过滤）与美股（约 1.4 万只，三所过滤）
的分页行情（服务端搜索/筛选/排序），与 ``/api/stock-list``（A 股，Phase 17.32）同契约。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)

router = APIRouter()

_MARKETS = {"hk", "us"}
_BOARDS = {
    "hk": {"all", "main", "gem", "funds", "cbbc", "warrant"},
    "us": {"all", "nyse", "nasdaq", "amex"},
}
_ORDERS = {"asc", "desc"}


@router.get("/api/global-quotes")
async def get_global_quotes(
    market: str = Query("hk", description="市场: hk|us"),
    board: str = Query("all", description="板块: hk=all|main|gem|funds|cbbc|warrant, us=all|nyse|nasdaq|amex"),
    q: str = Query("", description="代码/名称/英文名模糊搜索"),
    sort: str = Query("chg_pct", description="排序字段"),
    order: str = Query("desc", description="排序方向: asc|desc"),
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(100, ge=1, le=500, description="每页条数，最大 500"),
    refresh: bool = Query(False, description="强制刷新（跳过内存缓存）"),
) -> dict[str, Any]:
    """港股/美股行情分页查询。"""
    if market not in _MARKETS:
        raise HTTPException(status_code=400, detail=f"market 必须是 {sorted(_MARKETS)} 之一")
    if board not in _BOARDS[market]:
        raise HTTPException(status_code=400, detail=f"board 必须是 {sorted(_BOARDS[market])} 之一")
    if order not in _ORDERS:
        raise HTTPException(status_code=400, detail=f"order 必须是 {sorted(_ORDERS)} 之一")

    from tradingagents.dataflows.a_stock.global_quotes import query_global

    def _load() -> dict[str, Any]:
        return query_global(
            market=market,
            board=board,
            q=q,
            sort=sort,
            order=order,
            page=page,
            page_size=page_size,
            force=refresh,
        )

    try:
        return await run_in_threadpool(_load)
    except Exception as exc:  # 网络/数据源异常 → 500，前端显示错误态
        logger.error("global-quotes failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"港美股行情获取失败: {exc}") from exc


@router.get("/api/global-indices")
async def get_global_indices(
    refresh: bool = Query(False, description="强制刷新（跳过内存缓存）"),
) -> dict[str, Any]:
    """全球指数快照（美股三大 + 港股三 + A 股四，腾讯源，内存缓存 60s/600s）。"""
    from tradingagents.dataflows.a_stock.global_quotes import get_global_indices as _get

    def _load() -> dict[str, Any]:
        return _get(force=refresh)

    try:
        return await run_in_threadpool(_load)
    except Exception as exc:
        logger.error("global-indices failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"全球指数获取失败: {exc}") from exc
