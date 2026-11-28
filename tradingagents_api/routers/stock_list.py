"""全市场行情列表 API。

GET /api/stock-list — 约 5,200+ 只 A 股的分页行情（服务端搜索/筛选/排序）。

与 ``/api/realtime-prices``（自选股 ≤100 只）互补：本端点面向全市场浏览，
腾讯批量行情 + 内存缓存（交易时段 10s），过滤/排序/分页均在服务端完成，
前端只渲染当前页。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)

router = APIRouter()

_MARKETS = {"all", "sh", "sz", "bj"}
_BOARDS = {"all", "main", "star", "gem", "bse"}
_ORDERS = {"asc", "desc"}


@router.get("/api/stock-list")
async def get_stock_list(
    market: str = Query("all", description="市场: all|sh|sz|bj"),
    board: str = Query("all", description="板块: all|main|star|gem|bse"),
    q: str = Query("", description="代码或名称模糊搜索"),
    sort: str = Query("change_pct", description="排序字段"),
    order: str = Query("desc", description="排序方向: asc|desc"),
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(100, ge=1, le=500, description="每页条数，最大 500"),
    refresh: bool = Query(False, description="强制刷新（跳过内存缓存）"),
) -> dict[str, Any]:
    """全市场行情分页查询。"""
    if market not in _MARKETS:
        raise HTTPException(status_code=400, detail=f"market 必须是 {sorted(_MARKETS)} 之一")
    if board not in _BOARDS:
        raise HTTPException(status_code=400, detail=f"board 必须是 {sorted(_BOARDS)} 之一")
    if order not in _ORDERS:
        raise HTTPException(status_code=400, detail=f"order 必须是 {sorted(_ORDERS)} 之一")

    from tradingagents.dataflows.a_stock.market_quotes import query_market

    def _load() -> dict[str, Any]:
        return query_market(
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
        logger.error("stock-list failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"全市场行情获取失败: {exc}") from exc
