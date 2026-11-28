/**
 * Tests for the Phase 17.16 ShareLiftPanel (限售解禁，市场页 Tab).
 *
 * Must render structured rows for each view (detail / calendar / summary),
 * switch selectors per view, and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ShareLiftPanel from "./ShareLiftPanel";

const noop = () => {};

const baseProps = {
  view: "detail" as const,
  onViewChange: noop,
  period: "day" as const,
  onPeriodChange: noop,
  market: "all" as const,
  onMarketChange: noop,
  cycle: "month" as const,
  onCycleChange: noop,
};

describe("ShareLiftPanel", () => {
  const detail = {
    view: "detail",
    scope: "2026-10-01~2026-10-31",
    trade_date: "2026-10-01",
    total: 1,
    items: [
      {
        code: "601868",
        name: "中国能建",
        free_date: "2026-10-08",
        shares_type: "定向增发机构配售股份",
        current_shares: 254901.96,
        able_shares: 254901.96,
        lift_cap: 609215.69,
        free_ratio_pct: 7.86,
        close: 2.39,
        b20_pct: null,
        a20_pct: null,
        total_ratio_pct: 5.76,
        holder_num: 8,
      },
    ],
  };

  it("renders the detail view (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <ShareLiftPanel data={detail} rawMd="RAW_SHOULD_NOT_SHOW" {...baseProps} />,
    );
    expect(html).toContain("限售解禁");
    expect(html).toContain("解禁明细");
    expect(html).toContain("601868");
    expect(html).toContain("中国能建");
    expect(html).toContain("254901.96");
    expect(html).toContain("609215.69");
    expect(html).toContain("定向增发机构配售股份");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("renders the calendar view with period/market selectors", () => {
    const html = renderToStaticMarkup(
      <ShareLiftPanel
        data={{
          view: "calendar",
          scope: "全部股票",
          total: 1,
          items: [
            {
              when: "2026-08-13",
              org_count: 2,
              lift_shares: 354.61,
              lift_cap: 7841.83,
              index_price: 4663.95,
              index_chg_pct: -0.57,
            },
          ],
        }}
        {...baseProps}
        view="calendar"
      />,
    );
    expect(html).toContain("解禁日历");
    expect(html).toContain("2026-08-13");
    expect(html).toContain("7841.83");
    expect(html).toContain("科创板");
  });

  it("renders the summary view with cycle selector", () => {
    const html = renderToStaticMarkup(
      <ShareLiftPanel
        data={{
          view: "summary",
          scope: "月",
          total: 1,
          items: [
            { cycle: "月", org_count: 146, lift_shares: 1264843.44, lift_cap: 31348044.44 },
          ],
        }}
        {...baseProps}
        view="summary"
      />,
    );
    expect(html).toContain("解禁统计");
    expect(html).toContain("1264843.44");
    expect(html).toContain("31348044.44");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <ShareLiftPanel rawMd="RAW_FALLBACK_MD" {...baseProps} />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
