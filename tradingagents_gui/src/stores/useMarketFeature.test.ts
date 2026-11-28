import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import {
  useMarketFeature,
  clearFeatureCache,
  getFeatureCacheKey,
} from "./useMarketFeature";
import { api } from "../lib/api";

describe("useMarketFeature Hook", () => {
  beforeEach(() => {
    clearFeatureCache();
    vi.restoreAllMocks();
  });

  it("computes cache key correctly with and without params", () => {
    expect(getFeatureCacheKey("margin_detail", "000000")).toBe("margin_detail:000000:");
    expect(getFeatureCacheKey("indexconst", "000000", { index_type: 1 })).toBe(
      'indexconst:000000:{"index_type":1}',
    );
  });

  it("fetches and caches feature data smoothly", async () => {
    const mockEnvelope = {
      feature: "test_feat",
      ticker: "000000",
      date: "2026-10-29",
      data: { score: 99 },
      raw_md: "# Test Md",
    };

    const spy = vi
      .spyOn(api, "getAstockFeature")
      .mockResolvedValueOnce(mockEnvelope as any);

    const { result } = renderHook(() => useMarketFeature("test_feat"));

    expect(result.current.loading).toBe(true);

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.data).toEqual({ score: 99 });
    expect(result.current.rawMd).toBe("# Test Md");
    expect(spy).toHaveBeenCalledTimes(1);

    // Second hook call should hit cache immediately without calling API again
    const { result: secondResult } = renderHook(() => useMarketFeature("test_feat"));
    expect(secondResult.current.loading).toBe(false);
    expect(secondResult.current.data).toEqual({ score: 99 });
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
