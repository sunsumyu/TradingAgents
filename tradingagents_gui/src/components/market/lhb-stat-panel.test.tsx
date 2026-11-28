/**
 * Tests for the Phase 17.31 LhbStatPanel (龙虎榜·机构与个股统计).
 *
 * Renders the three structured sections (每日统计 / 席位追踪 / 上榜统计) when
 * items are present, falls back to raw markdown when absent, and lets the
 * user switch the 统计周期 selector.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import LhbStatPanel, { type LhbCycle } from "./LhbStatPanel";

const daily = {
  view: "lhb_org_daily",
  scope: "机构买卖每日统计",
  total: 1,
  items: [
    {
      date: "2026-09-30",
      code: "000002",
      name: "万科A",
      close: 4.26,
      change_pct: 4.41,
      buy_orgs: 2,
      sell_orgs: 0,
      buy_amt_wan: 17877.05,
      sell_amt_wan: 6059.86,
      net_buy_wan: 11817.19,
      accum_amt_wan: 515805.24,
      ratio_pct: 2.29,
      turnover_pct: 13.48,
      freecap_yi: 413.86,
      reason: "日振幅值达到15%的前5只证券",
    },
  ],
};

const seat = {
  view: "lhb_org_seat",
  scope: "机构席位追踪",
  total: 1,
  items: [
    {
      cycle: "近一年",
      code: "920088",
      name: "科力股份",
      board: "油服工程",
      close: 46.2,
      change_pct: 0.87,
      amount_wan: 761087.1,
      onlist_times: 64,
      buy_amt_wan: 72756.57,
      buy_times: 71,
      sell_amt_wan: 72439.84,
      sell_times: 71,
      net_buy_wan: 316.72,
      m1_pct: -16.0,
      m3_pct: 5.43,
      m6_pct: 6.96,
      y1_pct: 14.78,
    },
  ],
};

const stockStat = {
  view: "lhb_stock_statistic",
  scope: "个股上榜统计",
  total: 1,
  items: [
    {
      cycle: "近一年",
      code: "920088",
      name: "科力股份",
      last_date: "2026-08-21",
      close: 46.2,
      change_pct: 0.87,
      onlist_times: 74,
      buy_amt_wan: 431401.35,
      sell_amt_wan: 458765.18,
      net_buy_wan: -27363.84,
      deal_amt_wan: 890166.53,
      org_buy_times: 71,
      org_sell_times: 71,
      org_net_buy_wan: 316.72,
      org_buy_amt_wan: 72756.57,
      org_sell_amt_wan: 72439.84,
      m1_pct: -16.0,
      m3_pct: 5.43,
      m6_pct: 6.96,
      y1_pct: 14.78,
    },
  ],
};

describe("LhbStatPanel (Phase 17.31)", () => {
  it("renders the three structured sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <LhbStatPanel
        daily={daily}
        dailyRawMd="RAW_SHOULD_NOT_SHOW"
        seat={seat}
        seatRawMd=""
        stockStat={stockStat}
        stockStatRawMd=""
        cycle="04"
        onCycleChange={() => {}}
      />,
    );
    expect(html).toContain("机构买卖每日统计");
    expect(html).toContain("机构席位追踪");
    expect(html).toContain("个股上榜统计");
    expect(html).toContain("万科A");
    expect(html).toContain("科力股份");
    expect(html).toContain("油服工程");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <LhbStatPanel
        dailyRawMd="# RAW_DAILY_FALLBACK"
        seatRawMd="# RAW_SEAT_FALLBACK"
        stockStatRawMd="# RAW_STAT_FALLBACK"
        cycle="04"
        onCycleChange={() => {}}
      />,
    );
    expect(html).toContain("RAW_DAILY_FALLBACK");
    expect(html).toContain("RAW_SEAT_FALLBACK");
    expect(html).toContain("RAW_STAT_FALLBACK");
    expect(html).not.toContain("万科A");
  });

  it("switches the 统计周期 via the cycle selector", () => {
    const onCycleChange = vi.fn();
    render(
      <LhbStatPanel
        daily={daily}
        seat={seat}
        stockStat={stockStat}
        cycle="04"
        onCycleChange={onCycleChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "近一月" }));
    expect(onCycleChange).toHaveBeenCalledWith("01" as LhbCycle);
    fireEvent.click(screen.getByRole("button", { name: "近三月" }));
    expect(onCycleChange).toHaveBeenCalledWith("02" as LhbCycle);
  });
});
