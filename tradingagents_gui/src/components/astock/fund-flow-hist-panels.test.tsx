/**
 * Tests for the Phase 17.29 fund-flow history features.
 *
 * 1. FundFlowPanel gains a 大盘 sub-tab backed by `market_fund_flow_hist`
 *    (沪/深逐日主力净流入，push2his fflow daykline) — clicking the sub-tab
 *    renders the market series instead of the board tables.
 * 2. StockFundFlowHistPanel (个股 Tab「资金流历史」) renders the 13-column
 *    daily series and degrades to raw markdown when items are absent.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import FundFlowPanel from "./FundFlowPanel";
import StockFundFlowHistPanel from "./StockFundFlowHistPanel";

const marketData = {
  view: "market_fund_flow_hist",
  scope: "大盘资金流历史",
  total: 1,
  items: [
    {
      date: "2026-09-30",
      sh_main_net_yi: -59.27,
      sh_main_pct: -0.87,
      sh_close: 3842.19,
      sh_change_pct: 0.31,
      sz_main_net_yi: -77.02,
      sz_main_pct: -1.02,
      sz_close: 12887.62,
      sz_change_pct: -0.11,
    },
  ],
};

const stockData = {
  view: "stock_fund_flow_hist",
  scope: "个股资金流历史",
  total: 1,
  items: [
    {
      date: "2026-09-30",
      close: 1258.62,
      change_pct: 1.86,
      main_net_yi: 5.34,
      main_pct: 11.12,
      super_net_yi: 4.12,
      super_pct: 8.59,
      big_net_yi: 1.21,
      big_pct: 2.53,
      mid_net_yi: -5.33,
      mid_pct: -11.11,
      small_net_yi: -0.01,
      small_pct: -0.01,
    },
  ],
};

describe("FundFlowPanel 大盘 sub-tab (Phase 17.29)", () => {
  it("switches to the market series on the 大盘 sub-tab", () => {
    render(
      <FundFlowPanel
        market={marketData}
        marketRawMd="MARKET_RAW_FALLBACK"
      />,
    );
    expect(screen.getByText("大盘")).toBeTruthy();
    expect(screen.queryByText("3842.19")).toBeNull();
    fireEvent.click(screen.getByText("大盘"));
    expect(screen.getByText("3842.19")).toBeTruthy();
    expect(screen.getByText("12887.62")).toBeTruthy();
    expect(screen.getByText("2026-09-30")).toBeTruthy();
    expect(screen.queryByText("MARKET_RAW_FALLBACK")).toBeNull();
  });

  it("keeps the industry table as the default sub-tab", () => {
    const html = renderToStaticMarkup(
      <FundFlowPanel
        industry={{
          items: [{ board_name: "半导体", change_pct: 1.2, net_inflow_yi: 12.3 }],
          total: 1,
        }}
        market={marketData}
      />,
    );
    expect(html).toContain("半导体");
    expect(html).toContain("大盘");
    expect(html).not.toContain("3842.19");
  });
});

describe("StockFundFlowHistPanel (Phase 17.29)", () => {
  it("renders the daily main/super/big/mid/small series", () => {
    const html = renderToStaticMarkup(
      <StockFundFlowHistPanel data={stockData} rawMd="RAW_FALLBACK" />,
    );
    expect(html).toContain("资金流历史");
    expect(html).toContain("1258.62");
    expect(html).toContain("5.34");
    expect(html).toContain("11.12");
    expect(html).toContain("2026-09-30");
    expect(html).not.toContain("RAW_FALLBACK");
  });

  it("degrades to raw markdown when items are absent", () => {
    const html = renderToStaticMarkup(
      <StockFundFlowHistPanel data={{ items: [], total: 0 }} rawMd="RAW_ONLY_MD" />,
    );
    expect(html).toContain("RAW_ONLY_MD");
    expect(html).not.toContain("1258.62");
  });
});

describe("FundFlowPanel 个股 sub-tab (Phase 17.35)", () => {
  const stockRankData = {
    view: "stock_fund_flow_rank",
    scope: "个股资金流排名",
    sort: "main",
    order: "desc",
    total: 1,
    items: [
      {
        code: "600410",
        name: "华胜天成",
        price: 14.3,
        change_pct: 10.0,
        main_yi: 10.78,
        main_pct: 42.94,
        super_yi: 11.77,
        super_pct: 46.87,
        big_yi: -0.99,
        big_pct: -3.94,
        mid_yi: -5.09,
        mid_pct: -20.29,
        small_yi: -5.69,
        small_pct: -22.65,
      },
    ],
  };

  it("switches to the stock rank table on the 个股 sub-tab", () => {
    const { container } = render(
      <FundFlowPanel
        stock={stockRankData}
        stockRawMd="STOCK_RANK_RAW_FALLBACK"
      />,
    );
    expect(screen.getByText("个股")).toBeTruthy();
    expect(screen.queryByText("华胜天成")).toBeNull();
    fireEvent.click(screen.getByText("个股"));
    expect(screen.getByText("华胜天成")).toBeTruthy();
    expect(screen.getByText("600410")).toBeTruthy();
    // 净流入 float2 渲染（主力 10.78 亿 = 超大单 11.77 + 大单 -0.99）
    expect(container.innerHTML).toContain("10.78");
    expect(container.innerHTML).toContain("-0.99");
    expect(container.innerHTML).toContain("42.94%");
    expect(screen.queryByText("STOCK_RANK_RAW_FALLBACK")).toBeNull();
  });

  it("shows the empty state when rank data is absent", () => {
    render(<FundFlowPanel />);
    fireEvent.click(screen.getByText("个股"));
    expect(screen.getByText("暂无个股资金流排名数据")).toBeTruthy();
  });
});

describe("FundFlowPanel 板块历史 sub-tab (Phase 17.40)", () => {
  const boardHistData = {
    view: "board_fund_flow_hist",
    scope: "板块资金流历史",
    board: "半导体",
    code: "BK1036",
    total: 1,
    items: [
      {
        date: "2026-11-12",
        index_close: 2254.71,
        chg_pct: -0.84,
        main_yi: 23.53,
        main_pct: 0.8,
        super_yi: 6.58,
        super_pct: 0.22,
        big_yi: 16.94,
        big_pct: 0.57,
        mid_yi: -36.04,
        mid_pct: -1.22,
        small_yi: 12.51,
        small_pct: 0.42,
      },
    ],
  };

  it("switches to the board history table on the 板块历史 sub-tab", () => {
    const { container } = render(
      <FundFlowPanel
        boardHist={boardHistData}
        boardHistRawMd="BOARD_HIST_RAW_FALLBACK"
        boardHistKind="industry"
        boardHistName="半导体"
      />,
    );
    expect(screen.getByText("板块历史")).toBeTruthy();
    fireEvent.click(screen.getByText("板块历史"));
    // 板块选择输入框默认值（input value 不是文本节点）
    const input = screen.getByPlaceholderText("板块名称，如 半导体") as HTMLInputElement;
    expect(input.value).toBe("半导体");
    expect(container.innerHTML).toContain("2254.71");
    expect(container.innerHTML).toContain("23.53");
    expect(screen.queryByText("BOARD_HIST_RAW_FALLBACK")).toBeNull();
  });

  it("fires kind and name changes via selectors", () => {
    const onBoardHistKindChange = vi.fn();
    const onBoardHistNameChange = vi.fn();
    render(
      <FundFlowPanel
        boardHist={boardHistData}
        boardHistKind="industry"
        boardHistName="半导体"
        onBoardHistKindChange={onBoardHistKindChange}
        onBoardHistNameChange={onBoardHistNameChange}
      />,
    );
    fireEvent.click(screen.getByText("板块历史"));
    // 顶部子页签与板块 kind chips 均含「概念」→ 取板块 kind 组内的最后一个
    const conceptButtons = screen.getAllByRole("button", { name: "概念" });
    fireEvent.click(conceptButtons[conceptButtons.length - 1]);
    expect(onBoardHistKindChange).toHaveBeenCalledWith("concept");
    const input = screen.getByPlaceholderText("板块名称，如 半导体") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "人工智能" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onBoardHistNameChange).toHaveBeenCalledWith("人工智能");
  });
});
