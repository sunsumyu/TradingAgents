/**
 * Tests for the Phase 17.12 NationalHoldPanel (国家队持股，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback) for each of the
 * four views, show the report-period meta line, and degrade to markdown when
 * the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import NationalHoldPanel from "./NationalHoldPanel";

const noop = () => {};

describe("NationalHoldPanel", () => {
  const summaryData = {
    view: "summary",
    trade_date: "2026-06-30",
    total: 2,
    items: [
      { subject: "合计", hold_cap: 33320.49, cap_ratio_pct: 100.0 },
      { subject: "汇金持股", hold_cap: 31088.53, cap_ratio_pct: 93.3 },
    ],
  };

  const stocksData = {
    view: "stocks",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        code: "601988",
        name: "中国银行",
        org_num: 3,
        shares: 1985.43,
        hold_cap: 11356.67,
        shares_ratio_pct: 61.62,
        shares_change: 0.0,
        cap_change: 0.0,
        ratio_change: 0.0,
      },
    ],
  };

  const industryData = {
    view: "industry",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        industry: "银行Ⅱ",
        avg_shares_ratio_pct: 18.51,
        hold_count: 10,
        industry_count: 42,
        shares: 4757.53,
        hold_cap: 29595.99,
        industry_cap: 113953.36,
      },
    ],
  };

  const orgsData = {
    view: "orgs",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        holder: "全国社保基金一一五组合",
        hold_count: 19,
        shares: 1.44,
        hold_cap: 78.62,
        shares_ratio_pct: 20.95,
        shares_change: 0.88,
        cap_change: 60.19,
        avg_shares_ratio_pct: 1.1,
      },
    ],
  };

  it("renders the summary view (structured, no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <NationalHoldPanel
        data={summaryData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        view="summary"
        onViewChange={noop}
      />,
    );
    expect(html).toContain("国家队持股");
    expect(html).toContain("2026-06-30");
    expect(html).toContain("汇金持股");
    expect(html).toContain("33320.49");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("renders the stocks view", () => {
    const html = renderToStaticMarkup(
      <NationalHoldPanel
        data={stocksData}
        rawMd=""
        view="stocks"
        onViewChange={noop}
      />,
    );
    expect(html).toContain("601988");
    expect(html).toContain("中国银行");
    expect(html).toContain("61.62");
  });

  it("renders the industry view", () => {
    const html = renderToStaticMarkup(
      <NationalHoldPanel
        data={industryData}
        rawMd=""
        view="industry"
        onViewChange={noop}
      />,
    );
    expect(html).toContain("银行Ⅱ");
    expect(html).toContain("18.51");
    expect(html).toContain("113953.36");
  });

  it("renders the orgs view", () => {
    const html = renderToStaticMarkup(
      <NationalHoldPanel data={orgsData} rawMd="" view="orgs" onViewChange={noop} />,
    );
    expect(html).toContain("全国社保基金一一五组合");
    expect(html).toContain("20.95");
    expect(html).toContain("78.62");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <NationalHoldPanel
        rawMd="RAW_FALLBACK_MD"
        view="summary"
        onViewChange={noop}
      />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
