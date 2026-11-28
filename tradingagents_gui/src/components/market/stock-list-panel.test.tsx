/**
 * StockListPanel 测试 — 静态渲染断言（表头 / 行 / 涨跌配色 / 分页文案 / 空态）。
 *
 * 通过 initialData 注入数据，跳过挂载时的网络请求（renderToStaticMarkup
 * 不执行 useEffect），只验证渲染骨架与格式化。
 */

import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import StockListPanel from "./StockListPanel";
import type { StockListResponse } from "../../lib/types";

const SAMPLE: StockListResponse = {
  items: [
    {
      code: "600519",
      name: "贵州茅台",
      price: 1329.0,
      change: 16.03,
      change_pct: 1.22,
      open: 1311.57,
      high: 1329.88,
      low: 1301.68,
      last_close: 1312.97,
      volume: 38502,
      amount: 50.76,
      turnover_pct: 0.31,
      pe_ttm: 20.4,
      pb: 6.61,
      amplitude: 2.15,
      mcap_yi: 16613.58,
      float_mcap_yi: 16613.58,
      volume_ratio: 1.1,
      market: "sh",
      board: "main",
    },
    {
      code: "300750",
      name: "宁德时代",
      price: 277.0,
      change: -1.5,
      change_pct: -0.54,
      open: 278.0,
      high: 279.0,
      low: 276.0,
      last_close: 278.5,
      volume: 297424,
      amount: 82.2,
      turnover_pct: 0.7,
      pe_ttm: 15.08,
      pb: 3.44,
      amplitude: 1.1,
      mcap_yi: 11801.91,
      float_mcap_yi: 12817.48,
      volume_ratio: 0.7,
      market: "sz",
      board: "gem",
    },
  ],
  total: 5225,
  page: 1,
  page_size: 100,
  breadth: { up: 3061, down: 2022, flat: 142 },
  as_of: "2026-10-17T14:00:00",
  source: "tencent",
};

describe("StockListPanel", () => {
  it("renders toolbar, headers and rows", () => {
    const html = renderToStaticMarkup(<StockListPanel initialData={SAMPLE} />);
    // 工具栏
    expect(html).toContain("搜索代码 / 名称");
    expect(html).toContain("科创板");
    expect(html).toContain("创业板");
    // 表头列
    expect(html).toContain("最新价");
    expect(html).toContain("涨跌幅");
    expect(html).toContain("成交额(亿)");
    expect(html).toContain("PE(TTM)");
    expect(html).toContain("总市值(亿)");
    // 行数据
    expect(html).toContain("600519");
    expect(html).toContain("贵州茅台");
    expect(html).toContain("300750");
    // 涨跌配色（红涨/绿跌）
    expect(html).toContain("text-[#F23645]");
    expect(html).toContain("text-[#26A69A]");
    // 分页与统计
    expect(html).toContain("5,225");
    expect(html).toContain("1 / 53 页");
  });

  it("shows the loading state before data arrives", () => {
    const html = renderToStaticMarkup(<StockListPanel />);
    expect(html).toContain("加载全市场行情");
  });

  it("shows empty state when no rows", () => {
    const html = renderToStaticMarkup(
      <StockListPanel initialData={{ ...SAMPLE, items: [], total: 0 }} />,
    );
    expect(html).toContain("暂无行情数据");
  });

  it("handles clicking on a stock row and triggers onStockClick", () => {
    const onStockClick = vi.fn();
    render(<StockListPanel initialData={SAMPLE} onStockClick={onStockClick} />);

    const row = screen.getByText("贵州茅台").closest("tr");
    expect(row).not.toBeNull();
    fireEvent.click(row!);

    expect(onStockClick).toHaveBeenCalledWith("600519", "贵州茅台");
  });

  it("handles clicking the watchlist star button without triggering row click", () => {
    const onStockClick = vi.fn();
    render(<StockListPanel initialData={SAMPLE} onStockClick={onStockClick} />);

    const starButtons = screen.getAllByTitle("加入自选股");
    expect(starButtons.length).toBeGreaterThan(0);
    fireEvent.click(starButtons[0]);

    // Star button should have stopped propagation, onStockClick should not be called
    expect(onStockClick).not.toHaveBeenCalled();
    expect(starButtons[0].textContent).toContain("已加");
  });

  it("handles sorting by clicking sortable column headers", () => {
    render(<StockListPanel initialData={SAMPLE} />);

    const header = screen.getByTitle("按 最新价 排序");
    expect(header).not.toBeNull();
    fireEvent.click(header);
    // Click again to invert order
    fireEvent.click(header);
  });

  it("handles clicking market and board filter buttons", () => {
    render(<StockListPanel initialData={SAMPLE} />);

    const shBtn = screen.getByRole("button", { name: "沪" });
    fireEvent.click(shBtn);

    const gemBtn = screen.getByRole("button", { name: "创业板" });
    fireEvent.click(gemBtn);
  });
});
