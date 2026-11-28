/**
 * Tests for MarketOverviewPage click interactions.
 */

import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import MarketOverviewPage from "./MarketOverviewPage";
import { api } from "../../lib/api";
import { useConfigStore } from "../../stores/useConfigStore";
import { useAnalysisStore } from "../../stores/useAnalysisStore";
import { useMarketDataStore } from "../../stores/useMarketDataStore";

const MOCK_OVERVIEW_DATA = {
  indices: {},
  sh_gainers: [{ code: "600519", name: "贵州茅台", price: 1329.0, change_pct: 1.22 }],
  sh_losers: [],
  sz_gainers: [],
  sz_losers: [],
  boards: {},
  news: [],
  timestamp: "15:00:00",
  breadth: { up: 3000, down: 2000, flat: 100 },
};

describe("MarketOverviewPage Click Interactions", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useAnalysisStore.setState({ phase: "market_overview" });
    vi.spyOn(api, "getStockList").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      breadth: { up: 0, down: 0, flat: 0 },
      source: "tencent",
    } as any);
  });

  it("handles clicking tabs and switching between overview, stocklist, and secondary tabs", async () => {
    vi.spyOn(api, "getMarketOverview").mockResolvedValue(MOCK_OVERVIEW_DATA as any);
    vi.spyOn(api, "getAstockFeature").mockResolvedValue({
      feature: "ipo_declaration",
      ticker: "000000",
      date: "2026-09-02",
      data: { items: [] },
      raw_md: "IPO",
    } as any);

    render(<MarketOverviewPage />);

    await waitFor(() => {
      expect(screen.getByText("全景")).toBeDefined();
    });

    // Click on 行情 tab
    const stocklistTab = screen.getByRole("button", { name: "行情" });
    fireEvent.click(stocklistTab);
    expect(screen.getByPlaceholderText("搜索代码 / 名称")).toBeDefined();

    // Click on 新股 tab
    const ipoTab = screen.getByRole("button", { name: "新股" });
    fireEvent.click(ipoTab);

    // Click back to 全景 tab
    const overviewTab = screen.getByRole("button", { name: "全景" });
    fireEvent.click(overviewTab);
    expect(screen.getByText("贵州茅台")).toBeDefined();
  });

  it("updates config store and navigates to market_data when clicking a stock in overview", async () => {
    vi.spyOn(api, "getMarketOverview").mockResolvedValue(MOCK_OVERVIEW_DATA as any);
    const fetchMarketDataSpy = vi.spyOn(useMarketDataStore.getState(), "fetchMarketData").mockResolvedValue();

    render(<MarketOverviewPage />);

    await waitFor(() => {
      expect(screen.getByText("贵州茅台")).toBeDefined();
    });

    const stockRow = screen.getByText("贵州茅台").closest("tr");
    expect(stockRow).not.toBeNull();
    fireEvent.click(stockRow!);

    // Must have updated useConfigStore
    expect(useConfigStore.getState().config.ticker).toBe("600519");

    // Must have called fetchMarketData
    expect(fetchMarketDataSpy).toHaveBeenCalledWith("600519", expect.any(String));

    // Must have navigated to market_data phase
    expect(useAnalysisStore.getState().phase).toBe("market_data");
  });
});
