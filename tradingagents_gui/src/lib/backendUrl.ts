/**
 * Single source of truth for the backend base URL.
 *
 * Override at build/dev time with `VITE_BACKEND_URL`. The default port is kept
 * in sync with `tradingagents/config.py` (BACKEND_PORT). Keeping it here means a
 * port change touches exactly one frontend file instead of every API caller.
 */
export const BACKEND_URL =
  (import.meta.env.VITE_BACKEND_URL as string) || "http://127.0.0.1:8800";

/** WebSocket base URL derived from BACKEND_URL (http→ws, https→wss). */
export const BACKEND_WS_URL = BACKEND_URL.replace(/^http/, "ws");
