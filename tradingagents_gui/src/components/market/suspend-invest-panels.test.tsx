/**
 * Tests for the Phase 17.01 panels:
 *   - SuspendResumePanel   (停复牌信息，市场 Tab)
 *   - StockInvestmentPanel (公司证券投资「炒股榜」，市场 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import SuspendResumePanel from "./SuspendResumePanel";
import StockInvestmentPanel from "./StockInvestmentPanel";

describe("SuspendResumePanel", () => {
  const data = {
    items: [
      {
        code: "603183",
        name: "建研院",
        market: "上交所主板",
        suspend_date: "2026-09-30",
        suspend_start: "2026-09-30 09:30",
        resume_time: "-",
        expire: "连续停牌",
        reason: "刊登重要公告",
        predict_resume_date: "-",
      },
    ],
    report_date: "2026-09-30",
    total: 1,
  };

  it("renders structured suspend rows with date and count", () => {
    const html = renderToStaticMarkup(
      <SuspendResumePanel data={data} rawMd="SUS_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("停复牌信息");
    expect(html).toContain("2026-09-30");
    expect(html).toContain("建研院");
    expect(html).toContain("连续停牌");
    expect(html).toContain("刊登重要公告");
    expect(html).not.toContain("SUS_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<SuspendResumePanel rawMd="SUS_RAW" />);
    expect(html).toContain("SUS_RAW");
  });
});

describe("StockInvestmentPanel", () => {
  const data = {
    items: [
      {
        code: "000776",
        name: "广发证券",
        report_date: "2026-06-30",
        security_count: 11,
        income_yi: 140.22,
        market_value_yi: 4828.07,
        net_profit_yi: 116.52,
        profit_yoy_pct: 80.1,
        ratio_pct: 40.47,
      },
    ],
    total: 1,
  };

  it("renders structured investment rows with a count", () => {
    const html = renderToStaticMarkup(
      <StockInvestmentPanel data={data} rawMd="INV_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("公司证券投资");
    expect(html).toContain("共 1 条");
    expect(html).toContain("广发证券");
    expect(html).toContain("4828.07");
    expect(html).toContain("140.22");
    expect(html).not.toContain("INV_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<StockInvestmentPanel rawMd="INV_RAW" />);
    expect(html).toContain("INV_RAW");
  });
});
