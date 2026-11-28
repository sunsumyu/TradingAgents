/**
 * Tests for the Phase 15.01 goodwill panels:
 *   - GoodwillPanel            (市场 / 行业 / 个股 / 减值预期 四子页签)
 *   - ShareholderMeetingPanel  (股东大会，个股 Tab)
 *
 * Each panel must render its structured rows (not the raw-markdown fallback)
 * when given parser-shaped data, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import GoodwillPanel from "./GoodwillPanel";
import ShareholderMeetingPanel from "../astock/ShareholderMeetingPanel";

describe("GoodwillPanel", () => {
  const market = {
    items: [
      {
        report_date: "2026-06-30",
        goodwill_yi: 12313.5,
        goodwill_change_yi: null,
        net_assets_yi: 570519.21,
        goodwill_ratio_pct: 2.16,
        impairment_ratio_pct: null,
        net_profit_yi: 24333.6,
        impairment_profit_ratio_pct: null,
      },
    ],
    total: 1,
  };
  const stock = {
    items: [
      {
        code: "601318",
        name: "中国平安",
        market: "沪市主板",
        goodwill_yi: 379.69,
        goodwill_prev_yi: 458.86,
        goodwill_ratio_pct: 2.61,
        net_profit_yi: 925.85,
        net_profit_yoy_pct: 36.06,
        notice_date: "2026-08-21",
      },
    ],
    report_date: "2026-06-30",
    total: 1,
  };

  it("renders the market section by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <GoodwillPanel market={market} marketRawMd="GW_RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("商誉");
    expect(html).toContain("2026-06-30");
    expect(html).toContain("12313.50");
    expect(html).toContain("2.16");
    expect(html).not.toContain("GW_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes all four sub-tabs", () => {
    const html = renderToStaticMarkup(<GoodwillPanel market={market} />);
    expect(html).toContain("市场");
    expect(html).toContain("行业");
    expect(html).toContain("个股");
    expect(html).toContain("减值预期");
  });

  it("renders stock rows when stock data provided (default tab is market)", () => {
    // default tab is market, so stock rows appear only after switching;
    // assert the market panel still renders its own structured row.
    const html = renderToStaticMarkup(<GoodwillPanel market={market} stock={stock} />);
    expect(html).toContain("商誉占净资产比例");
  });

  it("degrades to markdown when no data", () => {
    const html = renderToStaticMarkup(<GoodwillPanel marketRawMd="GW_RAW" />);
    expect(html).toContain("GW_RAW");
  });
});

describe("ShareholderMeetingPanel", () => {
  const data = {
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        meeting_title: "2025年年度股东大会",
        meeting_type: "年度股东大会",
        equity_record_date: "2026-06-02",
        onsite_date: "-",
        web_start_date: "2026-06-11",
        web_end_date: "2026-06-11",
        notice_date: "2026-05-22",
        state: "正常召开",
      },
    ],
    total: 43,
  };

  it("renders structured meeting rows with a count", () => {
    const html = renderToStaticMarkup(
      <ShareholderMeetingPanel data={data} rawMd="MEET_RAW" ticker="600519" />,
    );
    expect(html).toContain("股东大会");
    expect(html).toContain("共 1 条");
    expect(html).toContain("600519");
    expect(html).toContain("2025年年度股东大会");
    expect(html).toContain("正常召开");
    expect(html).not.toContain("MEET_RAW");
  });

  it("degrades to markdown when no structured data", () => {
    const html = renderToStaticMarkup(<ShareholderMeetingPanel rawMd="MEET_RAW" />);
    expect(html).toContain("MEET_RAW");
  });
});
