/**
 * Tests for the Phase 17.34 MarginStockHistPanel (个股融资融券历史).
 *
 * Renders the structured table when items are present, falls back to raw
 * markdown when absent, and shows the stock code in the header.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import MarginStockHistPanel from "./MarginStockHistPanel";

const data = {
  view: "margin_stock_hist",
  code: "600519",
  total: 2,
  items: [
    {
      date: "2026-11-13",
      rz_ye: 15058351439.0,
      rz_buy: 363428328.0,
      rz_repay: 519622701.0,
      rz_net: -156194373.0,
      rq_vol: 221350,
      rq_ye: 317694801.0,
      rq_sell_vol: 10400,
      rq_net_sell: 4800,
      rzrq_ye: 15376046240.0,
      rz_pct: 0.84,
      close: 1435.26,
      chg_pct: 1.77,
    },
    {
      date: "2026-11-12",
      rz_ye: 15214545810.0,
      rz_buy: 371880306.0,
      rz_repay: 250843687.0,
      rz_net: 121036619.0,
      rq_vol: 216550,
      rq_ye: 305393968.5,
      rq_sell_vol: 7900,
      rq_net_sell: 2500,
      rzrq_ye: 15519939778.5,
      rz_pct: 0.86,
      close: 1410.27,
      chg_pct: 0.57,
    },
  ],
};

describe("MarginStockHistPanel (Phase 17.34)", () => {
  it("renders the structured table (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <MarginStockHistPanel data={data} rawMd="RAW_SHOULD_NOT_SHOW" ticker="600519" />,
    );
    expect(html).toContain("个股融资融券历史");
    expect(html).toContain("600519");
    expect(html).toContain("融资余额(元)");
    expect(html).toContain("融券余量(股)");
    expect(html).toContain("15058351439");
    expect(html).toContain("1435.26");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("falls back to raw markdown when data is absent", () => {
    const html = renderToStaticMarkup(
      <MarginStockHistPanel rawMd="# RAW_MARGIN_FALLBACK" ticker="600519" />,
    );
    expect(html).toContain("RAW_MARGIN_FALLBACK");
    expect(html).not.toContain("15058351439");
  });
});
