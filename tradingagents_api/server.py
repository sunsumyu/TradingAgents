"""FastAPI server — application factory.

All route logic lives in ``routers/`` modules.  This file owns only the
FastAPI application instance, CORS, router wiring, and the CLI entry point.

Production (what ``start_gui.py`` launches via ``_start_backend.py``; the
default host/port come from ``tradingagents.config``, 127.0.0.1:8800):
    python -m granian --interface asgi --host 127.0.0.1 --port 8800 tradingagents_api.server:app

Dev reload (``python -m tradingagents_api.server``): uvicorn on 0.0.0.0:8000.
There is no authentication layer, so that entry point is reachable from the
LAN — use it only on a trusted network.
"""

from __future__ import annotations

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import (
    alerts,
    analysis,
    astock,
    backtest,
    cache,
    chart_export,
    config,
    global_quotes,
    health,
    hot_stocks,
    market,
    market_overview,
    portfolio,
    providers,
    realtime,
    screener,
    stock_list,
    watchlist,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="TradingAgents API",
    description="Backend API for the TradingAgents GUI",
    version="1.0.0",
)

# CORS: allow all origins for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Register routers
# ---------------------------------------------------------------------------

for _router in (
    health,
    providers,
    alerts,
    watchlist,
    analysis,
    market,
    market_overview,
    astock,
    backtest,
    chart_export,
    screener,
    portfolio,
    realtime,
    config,
    cache,
    hot_stocks,
    stock_list,
    global_quotes,
):
    app.include_router(_router.router)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def main():
    """Run the server with uvicorn in reload mode (dev entry; binds 0.0.0.0:8000)."""
    import uvicorn

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    uvicorn.run(
        "tradingagents_api.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    main()
