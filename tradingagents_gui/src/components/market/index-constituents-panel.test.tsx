/**
 * Tests for the Phase 17.08 IndexConstituentsPanel (指数成分股，市场页 Tab).
 *
 * Must render the structured constituent rows (not the raw-markdown fallback),
 * expose all 13 index selector buttons, and degrade to markdown when empty.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import IndexConstituentsPanel, { INDEX_OPTIONS } from "./IndexConstituentsPanel";

describe("IndexConstituentsPanel", () => {
  const data = {
    index: 1,
    index_name: "沪深300",
    trade_date: "2026-09-30",
    total: 300,
    items: [
      {
        code: "300308",
        name: "中际旭创",
        close: 808.44,
        change_pct: -0.56,
        weight: 3.67,
        industry: "通信设备",
        region: "烟台市",
        eps: 12.31,
        bps: 35.74,
        roe: 37.62,
        total_shares: 11.78,
        free_shares: 11.1,
        free_cap: 8973.17,
      },
    ],
  };

  it("renders structured rows by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <IndexConstituentsPanel data={data} rawMd="RAW_SHOULD_NOT_SHOW" indexType={1} onIndexChange={() => {}} />,
    );
    expect(html).toContain("指数成分股");
    expect(html).toContain("沪深300");
    expect(html).toContain("2026-09-30");
    expect(html).toContain("300308");
    expect(html).toContain("中际旭创");
    expect(html).toContain("808.44");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("exposes all 13 index selectors", () => {
    const html = renderToStaticMarkup(
      <IndexConstituentsPanel indexType={1} onIndexChange={() => {}} />,
    );
    expect(INDEX_OPTIONS).toHaveLength(13);
    for (const name of ["沪深300", "上证50", "中证500", "科创50", "中证A50", "中证A500", "中证1000", "深证50", "中小100", "北证50", "上证180", "中证A100", "中证2000"]) {
      expect(html).toContain(name);
    }
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <IndexConstituentsPanel rawMd="RAW_FALLBACK_MD" indexType={1} onIndexChange={() => {}} />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
