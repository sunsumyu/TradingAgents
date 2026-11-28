/**
 * Tests for the Phase 17.06 LimitPoolPanel (涨停板行情，市场页 Tab).
 *
 * Must render the default 涨停股池 structured rows (not the raw-markdown
 * fallback), expose all five sub-tabs, and degrade to markdown when empty.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import LimitPoolPanel from "./LimitPoolPanel";

describe("LimitPoolPanel", () => {
  const zt = {
    pool: "zt_pool",
    trade_date: "2026-09-30",
    total: 2,
    items: [
      {
        code: "002058",
        name: "紫竹高科",
        price: 20.2,
        change_pct: 10.02,
        amount_yi: 0.51,
        float_mv_yi: 28.96,
        total_mv_yi: 28.98,
        turnover_pct: 1.77,
        seal_fund_yi: 0.69,
        first_seal_time: "09:25:00",
        last_seal_time: "09:25:00",
        break_count: 0,
        board_count: 2,
        zt_stat: "2天2板",
        industry: "电池",
      },
    ],
  };
  const dt = {
    pool: "dt_pool",
    trade_date: "2026-09-30",
    total: 1,
    items: [{ code: "600156", name: "华升股份", price: 7.35, change_pct: -10.04, industry: "纺织制造" }],
  };

  it("renders the 涨停股池 structured rows by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <LimitPoolPanel zt={zt} ztRawMd="ZT_RAW_SHOULD_NOT_SHOW" dt={dt} />,
    );
    expect(html).toContain("涨停板行情");
    expect(html).toContain("2026-09-30");
    expect(html).toContain("002058");
    expect(html).toContain("紫竹高科");
    expect(html).toContain("20.20");
    expect(html).toContain("2天2板");
    expect(html).toContain("电池");
    expect(html).not.toContain("ZT_RAW_SHOULD_NOT_SHOW");
  });

  it("exposes all five sub-tabs", () => {
    const html = renderToStaticMarkup(<LimitPoolPanel zt={zt} />);
    for (const label of ["涨停", "跌停", "炸板", "强势", "次新"]) {
      expect(html).toContain(label);
    }
  });

  it("degrades to markdown when the pool data is absent", () => {
    const html = renderToStaticMarkup(<LimitPoolPanel ztRawMd="ZT_RAW_FALLBACK" />);
    expect(html).toContain("ZT_RAW_FALLBACK");
  });
});
