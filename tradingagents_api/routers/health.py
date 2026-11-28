"""Health check and utility endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def health_check():
    """Health check endpoint with feature registry summary (Phase 17.70)."""
    try:
        from tradingagents_api.astock_features import FEATURE_TABLE

        total = len(FEATURE_TABLE)
        structured = sum(
            1
            for entry in FEATURE_TABLE.values()
            if entry.get("parse") is not None
            and entry["parse"].__name__ != "_passthrough_parser"
        )
    except Exception:
        total = structured = 0
    return {
        "status": "ok",
        "service": "tradingagents-api",
        "features": {"total": total, "structured": structured},
    }


@router.get("/api/today")
async def get_today():
    """Return today's date in YYYY-MM-DD format (server-side, always accurate)."""
    from datetime import date
    return {"date": date.today().isoformat()}
