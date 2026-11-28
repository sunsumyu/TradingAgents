/**
 * Tests for the Phase 17.35 MarginBoardIntervalPanel (融资融券·板块区间明细).
 *
 * Renders the structured table when items are present, falls back to raw
 * markdown when absent, and exposes 区间/板块 type selectors.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import MarginBoardIntervalPanel from "./MarginBoardIntervalPanel";

const data = {
  view: "margin_board_interval",
  scope: "融资融券板块区间",
  trade_date: "2026-11-13",
  board_type: "行业",
  interval_type: "3日",
  total: 2,
  items: [
    {
      board: "半导体",
      fin_balance: 159422468847.0,
      fin_ratio_pct: 3.14,
      fin_buy: 87323713828.0,
      fin_repay: 85922342031.0,
      fin_netbuy: 1401371797.0,
      margin_balance: 160479112808.86,
      loan_balance: 1056643961.86,
      loan_vol: 15213334,
      loan_netsell: 91082448.7,
    },
    {
      board: "证券Ⅱ",
      fin_balance: 77648241197.0,
      fin_ratio_pct: 4.18,
      fin_buy: 4327985475.0,
      fin_repay: 4362891729.0,
      fin_netbuy: -34906254.0,
      margin_balance: 77990676266.22,
      loan_balance: 342435069.22,
      loan_vol: 43359546,
      loan_netsell: 24073203.8,
    },
  ],
};

describe("MarginBoardIntervalPanel (Phase 17.35)", () => {
  it("renders the structured table (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MarginBoardIntervalPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        intervalType="3日"
        boardType="行业"
        onIntervalChange={() => {}}
        onBoardTypeChange={() => {}}
      />,
    );
    expect(html).toContain("板块区间明细");
    expect(html).toContain("半导体");
    expect(html).toContain("证券Ⅱ");
    expect(html).toContain("159422468847");
    expect(html).toContain("截止 2026-11-13");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown when data is absent", () => {
    const html = renderToStaticMarkup(
      <MarginBoardIntervalPanel
        rawMd="# RAW_MARGIN_INTERVAL_FALLBACK"
        intervalType="3日"
        boardType="行业"
        onIntervalChange={() => {}}
        onBoardTypeChange={() => {}}
      />,
    );
    expect(html).toContain("RAW_MARGIN_INTERVAL_FALLBACK");
    expect(html).not.toContain("半导体");
  });

  it("fires interval and board type changes via the selectors", () => {
    const onIntervalChange = vi.fn();
    const onBoardTypeChange = vi.fn();
    render(
      <MarginBoardIntervalPanel
        data={data}
        intervalType="3日"
        boardType="行业"
        onIntervalChange={onIntervalChange}
        onBoardTypeChange={onBoardTypeChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "5日" }));
    expect(onIntervalChange).toHaveBeenCalledWith("5日");
    fireEvent.click(screen.getByRole("button", { name: "概念" }));
    expect(onBoardTypeChange).toHaveBeenCalledWith("概念");
  });
});
