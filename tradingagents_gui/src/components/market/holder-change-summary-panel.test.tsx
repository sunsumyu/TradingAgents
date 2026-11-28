/**
 * Tests for the Phase 17.36 HolderChangeSummaryPanel (增减持·市场概况).
 *
 * Renders the structured table when items are present, falls back to raw
 * markdown when absent, and exposes 口径/粒度 selectors.
 */

import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import HolderChangeSummaryPanel from "./HolderChangeSummaryPanel";

const data = {
  view: "holder_change_summary",
  scope: "增减持市场概况",
  kind: "shareholder",
  period: "day",
  total: 1,
  items: [
    {
      date: "2026-11-10",
      increase_amt_wan: 145782.8,
      increase_times: 5,
      decrease_amt_wan: 19782.33,
      decrease_times: 4,
      net_amt_wan: 126000.46,
      increase_shares_wan: 1317.15,
      decrease_shares_wan: 2299.26,
      net_shares_wan: -982.11,
      hs300_close: 4059.11,
      hs300_chg_pct: 0.07,
    },
  ],
};

describe("HolderChangeSummaryPanel (Phase 17.36)", () => {
  it("renders the structured table (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <HolderChangeSummaryPanel
        data={data}
        rawMd="RAW_SHOULD_NOT_SHOW"
        kind="shareholder"
        period="day"
        onKindChange={() => {}}
        onPeriodChange={() => {}}
      />,
    );
    expect(html).toContain("市场概况");
    expect(html).toContain("2026-11-10");
    expect(html).toContain("145782.80");
    expect(html).toContain("4059.11");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown when data is absent", () => {
    const html = renderToStaticMarkup(
      <HolderChangeSummaryPanel
        rawMd="# RAW_HCS_FALLBACK"
        kind="shareholder"
        period="day"
        onKindChange={() => {}}
        onPeriodChange={() => {}}
      />,
    );
    expect(html).toContain("RAW_HCS_FALLBACK");
    expect(html).not.toContain("145782.80");
  });

  it("fires kind and period changes via the selectors", () => {
    const onKindChange = vi.fn();
    const onPeriodChange = vi.fn();
    render(
      <HolderChangeSummaryPanel
        data={data}
        kind="shareholder"
        period="day"
        onKindChange={onKindChange}
        onPeriodChange={onPeriodChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "高管持股" }));
    expect(onKindChange).toHaveBeenCalledWith("executive");
    fireEvent.click(screen.getByRole("button", { name: "月" }));
    expect(onPeriodChange).toHaveBeenCalledWith("month");
  });
});
