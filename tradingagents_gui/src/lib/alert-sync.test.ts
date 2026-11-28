/**
 * Unit tests for alert-sync pure functions (ticket #12).
 *
 * Covers condition mapping, payload construction, server->local
 * conversion, and the tombstone queue (localStorage-backed).
 */

import { describe, it, expect, beforeEach, vi } from "vitest";
import {
  toServerCondition,
  checkServerAlerts,
  describeServerAlert,
  isServerOnlyCondition,
  fromServerCondition,
  buildSyncPayload,
  fromServerAlerts,
  loadTombstones,
  addTombstone,
  type ServerAlert,
} from "./alert-sync";
import type { PriceAlert } from "./types";

// ── Fixtures ─────────────────────────────────────────────────────────────────

function localAlert(overrides: Partial<PriceAlert> = {}): PriceAlert {
  return {
    id: "a1",
    ticker: "600519",
    name: "贵州茅台",
    condition: "above",
    target_price: 1800,
    enabled: true,
    triggered: false,
    created_at: "2026-08-29T00:00:00.000Z",
    ...overrides,
  };
}

function serverAlert(overrides: Partial<ServerAlert> = {}): ServerAlert {
  return {
    id: "a1",
    ticker: "600519",
    condition: "price_above",
    threshold: 1800,
    indicator: null,
    message: "",
    enabled: true,
    triggered: false,
    created_at: 1000,
    triggered_at: null,
    updated_at: 100,
    ...overrides,
  };
}

// ── Condition mapping ────────────────────────────────────────────────────────

describe("condition mapping", () => {
  it("maps local above/below to server price conditions", () => {
    expect(toServerCondition("above")).toBe("price_above");
    expect(toServerCondition("below")).toBe("price_below");
  });

  it("round-trips server conditions transparently", () => {
    expect(fromServerCondition("price_above")).toBe("above");
    expect(fromServerCondition("price_below")).toBe("below");
    expect(fromServerCondition("indicator_above")).toBe("indicator_above");
    expect(fromServerCondition("cross_below")).toBe("cross_below");
  });

  it("unknown local conditions pass through unchanged", () => {
    expect(toServerCondition("volume_above")).toBe("volume_above");
  });
});

// ── Payload construction ─────────────────────────────────────────────────────

describe("buildSyncPayload", () => {
  it("maps local alerts to server shape", () => {
    const payload = buildSyncPayload(
      [localAlert({ triggered: true, updated_at: 500 })],
      [],
    );
    expect(payload.alerts).toHaveLength(1);
    const alert = payload.alerts[0];
    expect(alert.condition).toBe("price_above");
    expect(alert.threshold).toBe(1800);
    expect(alert.triggered).toBe(true);
    expect(alert.updated_at).toBe(500);
    expect(alert.created_at).toBe(
      Math.floor(new Date("2026-08-29T00:00:00.000Z").getTime() / 1000),
    );
  });

  it("missing updated_at defaults to now", () => {
    const payload = buildSyncPayload([localAlert()], []);
    const now = Math.floor(Date.now() / 1000);
    expect(payload.alerts[0].updated_at).toBeGreaterThanOrEqual(now - 5);
    expect(payload.alerts[0].updated_at).toBeLessThanOrEqual(now + 5);
  });

  it("carries tombstones verbatim", () => {
    const payload = buildSyncPayload([], [
      { id: "a2", deleted_at: 300 },
    ]);
    expect(payload.deleted).toEqual([{ id: "a2", deleted_at: 300 }]);
  });
});

// ── Server -> local conversion ───────────────────────────────────────────────

describe("fromServerAlerts", () => {
  it("converts server alerts and preserves local names", () => {
    const result = fromServerAlerts(
      [serverAlert()],
      [localAlert({ name: "本地名称" })],
    );
    expect(result).toHaveLength(1);
    expect(result[0].condition).toBe("above");
    expect(result[0].target_price).toBe(1800);
    expect(result[0].name).toBe("本地名称");
    expect(result[0].created_at).toBe(new Date(1000 * 1000).toISOString());
    expect(result[0].updated_at).toBe(100);
  });

  it("unknown server conditions keep their raw value", () => {
    const result = fromServerAlerts(
      [serverAlert({ condition: "indicator_below", indicator: "RSI" })],
      [],
    );
    expect(result[0].condition).toBe("indicator_below");
    expect(result[0].name).toBeNull();
  });

  it("server alerts not present locally get no name", () => {
    const result = fromServerAlerts([serverAlert()], []);
    expect(result[0].name).toBeNull();
  });
});

// ── Tombstone queue ──────────────────────────────────────────────────────────

describe("tombstone queue", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("starts empty", () => {
    expect(loadTombstones()).toEqual([]);
  });

  it("addTombstone appends and persists", () => {
    const next = addTombstone("a1");
    expect(next).toHaveLength(1);
    expect(next[0].id).toBe("a1");
    expect(next[0].deleted_at).toBeGreaterThan(0);
    expect(loadTombstones()).toHaveLength(1);
  });

  it("addTombstone dedupes by id", () => {
    addTombstone("a1");
    addTombstone("a1");
    addTombstone("a2");
    const stored = loadTombstones();
    expect(stored).toHaveLength(2);
    expect(stored.map((t) => t.id).sort()).toEqual(["a1", "a2"]);
  });

  it("corrupted storage falls back to empty", () => {
    localStorage.setItem("tradingagents_alert_tombstones", "not json");
    expect(loadTombstones()).toEqual([]);
  });
});


describe("server-only conditions (Phase 17.02)", () => {
  it("classifies price conditions as local, everything else as server-only", () => {
    expect(isServerOnlyCondition("above")).toBe(false);
    expect(isServerOnlyCondition("below")).toBe(false);
    expect(isServerOnlyCondition("volume_above")).toBe(true);
    expect(isServerOnlyCondition("indicator_below")).toBe(true);
    expect(isServerOnlyCondition("cross_above")).toBe(true);
  });

  it("round-trips server conditions through fromServerCondition", () => {
    expect(fromServerCondition("price_above")).toBe("above");
    expect(isServerOnlyCondition(fromServerCondition("price_above"))).toBe(false);
    expect(isServerOnlyCondition(fromServerCondition("cross_below"))).toBe(true);
  });

  it("describes server alerts in human-readable notifications", () => {
    const vol = describeServerAlert({
      id: "a", ticker: "600519", condition: "volume_above", threshold: 50000,
      indicator: null, message: "", enabled: true, triggered: true,
      created_at: 0, triggered_at: null, updated_at: 0,
    });
    expect(vol.title).toContain("600519");
    expect(vol.body).toContain("50000");

    const cross = describeServerAlert({
      id: "b", ticker: "600519", condition: "cross_above", threshold: 0,
      indicator: "MA20", message: "", enabled: true, triggered: true,
      created_at: 0, triggered_at: null, updated_at: 0,
    });
    expect(cross.title).toContain("上穿");
    expect(cross.body).toContain("MA20");
  });

  it("checkServerAlerts posts price+volume and returns the payload", async () => {
    const calls: { url: string; body: unknown }[] = [];
    const fetchStub = (async (url: string, init?: RequestInit) => {
      calls.push({ url, body: JSON.parse(String(init?.body)) });
      return new Response(
        JSON.stringify({ triggered: [], unevaluated: [] }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }) as unknown as typeof fetch;
    vi.stubGlobal("fetch", fetchStub);
    const result = await checkServerAlerts("600519", 1850.0, 42000);
    expect(result).toEqual({ triggered: [], unevaluated: [] });
    expect(calls[0].url).toContain("/api/alerts/check");
    expect(calls[0].body).toEqual({ ticker: "600519", price: 1850.0, volume: 42000 });
  });

  it("checkServerAlerts returns null on failure (local-first continues)", async () => {
    vi.stubGlobal("fetch", (async () => new Response("err", { status: 500 })) as unknown as typeof fetch);
    expect(await checkServerAlerts("600519", 1850.0, 0)).toBeNull();
    vi.stubGlobal("fetch", (async () => {
      throw new TypeError("network down");
    }) as unknown as typeof fetch);
    expect(await checkServerAlerts("600519", 1850.0, 0)).toBeNull();
  });
});
