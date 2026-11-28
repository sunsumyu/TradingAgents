/**
 * Tests for the Phase 17.04 EarningsReportPanel (业绩报表，个股 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback) when given
 * parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import EarningsReportPanel from "../astock/EarningsReportPanel";

describe("EarningsReportPanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        report_date: "2026-06-30",
        revenue_yi: 922.78,
        revenue_yoy_pct: 1.3,
        net_profit_yi: 445.17,
        profit_yoy_pct: -1.95,
        eps: 35.57,
        bps: 200.99,
        roe_pct: 16.75,
        gross_margin_pct: 89.56,
        dividend_plan: "不分配不转增",
        notice_date: "2026-08-15",
      },
    ],
    report_date: "2026-06-30",
    total: 1,
  };

  it("renders structured earnings rows with a count", () => {
    const html = renderToStaticMarkup(
      <EarningsReportPanel data={data} rawMd="ERN_RAW_SHOULD_NOT_SHOW" ticker="600519" />,
    );
    expect(html).toContain("业绩报表");
    expect(html).toContain("共 1 期");
    expect(html).toContain("2026-06-30");
    expect(html).toContain("922.78");
    expect(html).toContain("445.17");
    expect(html).toContain("不分配不转增");
    expect(html).not.toContain("ERN_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<EarningsReportPanel rawMd="ERN_RAW" />);
    expect(html).toContain("ERN_RAW");
  });
});
