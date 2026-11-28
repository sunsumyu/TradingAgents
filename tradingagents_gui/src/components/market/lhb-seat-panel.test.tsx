/**
 * Tests for the Phase 17.34 LhbSeatPanel (龙虎榜·营业部统计).
 *
 * Renders the three structured sections (每日活跃营业部 / 上榜统计 / 回报排行)
 * when items are present, falls back to raw markdown when absent, and lets the
 * user switch the 统计周期 selector.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import LhbSeatPanel, { type LhbSeatCycle } from "./LhbSeatPanel";

const daily = {
  view: "lhb_seat_daily",
  scope: "每日活跃营业部",
  trade_date: "2026-11-13",
  total: 1,
  items: [
    {
      date: "2026-11-13",
      abbr: "民生证券慈溪影清路证券营业部",
      full_name: "民生证券股份有限公司慈溪影清路证券营业部",
      buy_times: 1,
      sell_times: 0,
      buy_amt_wan: 34427.19,
      sell_amt_wan: null,
      net_amt_wan: 34427.19,
      stock: "文投控股(600715)",
    },
  ],
};

const statistic = {
  view: "lhb_seat_statistic",
  scope: "营业部上榜统计",
  cycle: "近一月",
  total: 1,
  items: [
    {
      cycle: "近一月",
      abbr: "深股通专用",
      full_name: "深股通专用",
      onlist_times: 415,
      amount_wan: 7727183.23,
      buy_amt_wan: 3913574.79,
      buy_times: 414,
      sell_amt_wan: 3813608.44,
      sell_times: 414,
    },
  ],
};

const seatReturn = {
  view: "lhb_seat_return",
  scope: "营业部回报排行",
  cycle: "近一月",
  total: 1,
  items: [
    {
      cycle: "近一月",
      abbr: "西部证券上海分公司",
      full_name: "西部证券股份有限公司上海分公司",
      avg_increase_1d_pct: 10.04,
      rise_prob_1d_pct: 100.0,
      sample_1d: 1,
      avg_increase_2d_pct: 4.84,
      rise_prob_2d_pct: 100.0,
      sample_2d: 1,
      avg_increase_3d_pct: -2.87,
      rise_prob_3d_pct: 0.0,
      sample_3d: 1,
      avg_increase_5d_pct: -12.54,
      rise_prob_5d_pct: 0.0,
      sample_5d: 1,
      avg_increase_10d_pct: -9.32,
      rise_prob_10d_pct: 0.0,
      sample_10d: 1,
    },
  ],
};

describe("LhbSeatPanel (Phase 17.34)", () => {
  it("renders the three structured sections (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <LhbSeatPanel
        daily={daily}
        dailyRawMd="RAW_SHOULD_NOT_SHOW"
        statistic={statistic}
        statisticRawMd=""
        seatReturn={seatReturn}
        seatReturnRawMd=""
        cycle="04"
        onCycleChange={() => {}}
      />,
    );
    expect(html).toContain("每日活跃营业部");
    expect(html).toContain("营业部上榜统计");
    expect(html).toContain("营业部回报排行");
    expect(html).toContain("民生证券慈溪影清路证券营业部");
    expect(html).toContain("深股通专用");
    expect(html).toContain("西部证券上海分公司");
    expect(html).toContain("文投控股(600715)");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown sections when data is absent", () => {
    const html = renderToStaticMarkup(
      <LhbSeatPanel
        dailyRawMd="# RAW_DAILY_FALLBACK"
        statisticRawMd="# RAW_STAT_FALLBACK"
        seatReturnRawMd="# RAW_RETURN_FALLBACK"
        cycle="04"
        onCycleChange={() => {}}
      />,
    );
    expect(html).toContain("RAW_DAILY_FALLBACK");
    expect(html).toContain("RAW_STAT_FALLBACK");
    expect(html).toContain("RAW_RETURN_FALLBACK");
    expect(html).not.toContain("深股通专用");
  });

  it("switches the 统计周期 via the cycle selector", () => {
    const onCycleChange = vi.fn();
    render(
      <LhbSeatPanel
        daily={daily}
        statistic={statistic}
        seatReturn={seatReturn}
        cycle="04"
        onCycleChange={onCycleChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "近一月" }));
    expect(onCycleChange).toHaveBeenCalledWith("01" as LhbSeatCycle);
    fireEvent.click(screen.getByRole("button", { name: "近三月" }));
    expect(onCycleChange).toHaveBeenCalledWith("02" as LhbSeatCycle);
  });
});
