/**
 * Tests for AstockFeatureTabs (interactive click tests and React Hooks safety).
 */

import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import AstockFeatureTabs from "./AstockFeatureTabs";
import { api } from "../../lib/api";

describe("AstockFeatureTabs click and hook interaction tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("returns null for non-A-share code without violating rules of hooks", () => {
    const { container, rerender } = render(<AstockFeatureTabs ticker="AAPL" date="2026-09-02" />);
    expect(container.firstChild).toBeNull();

    // Rerender with another US ticker
    rerender(<AstockFeatureTabs ticker="NVDA" date="2026-09-02" />);
    expect(container.firstChild).toBeNull();

    // Now rerender with an A-share ticker — must NOT throw "Rendered more hooks" error
    rerender(<AstockFeatureTabs ticker="600519" date="2026-09-02" />);
    expect(screen.getByText("筹码分布")).toBeDefined();
    expect(screen.getByText("龙虎榜")).toBeDefined();
  });

  it("handles clicking on tabs and lazy-fetches features", async () => {
    const mockFeatureResponse = {
      feature: "dragon_tiger",
      ticker: "600519",
      date: "2026-09-02",
      data: { buy_seats: [], sell_seats: [] },
      raw_md: "# 龙虎榜数据",
    };

    const spy = vi.spyOn(api, "getAstockFeature").mockResolvedValue(mockFeatureResponse as any);

    render(<AstockFeatureTabs ticker="600519" date="2026-09-02" />);

    // Initially shows placeholder
    expect(screen.getByText("点击上方标签查看 A 股特色数据")).toBeDefined();

    // Click on 龙虎榜 tab
    const dragonTab = screen.getByRole("button", { name: "龙虎榜" });
    fireEvent.click(dragonTab);

    expect(spy).toHaveBeenCalledWith("dragon_tiger", "600519", "2026-09-02", expect.any(AbortSignal));

    await waitFor(() => {
      expect(screen.queryByText("正在加载…")).toBeNull();
    });

    // Clicking the same tab again does NOT re-fetch (uses cache)
    fireEvent.click(dragonTab);
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
