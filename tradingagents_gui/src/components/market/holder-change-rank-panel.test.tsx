/**
 * Tests for the Phase 17.10 HolderChangeRankPanel (增减持榜，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * kind/direction/period meta and row count, expose the three selector groups,
 * and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HolderChangeRankPanel from "./HolderChangeRankPanel";

describe("HolderChangeRankPanel", () => {
  const data = {
    kind: "shareholder",
    kind_name: "股东增减持排名",
    direction: "净增持",
    period: "近一月",
    trade_date: "2026-09-30",
    total: 2,
    items: [
      {
        code: "600673",
        name: "东阳光",
        amount: 599902769,
        free_cap_pct: 0.66,
        shares: 19164260,
        avg_price: 31.3,
        trades: 2,
      },
      {
        code: "688012",
        name: "中微公司",
        amount: -17029234562,
        free_cap_pct: 5.67,
        shares: -48929251,
        avg_price: 348.04,
        trades: 10,
      },
    ],
  };

  const base = {
    kind: "shareholder" as const,
    direction: "increase" as const,
    period: "1",
    onKindChange: () => {},
    onDirectionChange: () => {},
    onPeriodChange: () => {},
  };

  it("renders structured rows by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <HolderChangeRankPanel {...base} data={data} rawMd="RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("增减持排名");
    expect(html).toContain("股东增减持排名 · 净增持 · 近一月 · 2026-09-30 · 共 2 只");
    expect(html).toContain("600673");
    expect(html).toContain("东阳光");
    expect(html).toContain("19164260");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("exposes kind / direction / period selector groups", () => {
    const html = renderToStaticMarkup(<HolderChangeRankPanel {...base} data={data} />);
    expect(html).toContain("股东增减持");
    expect(html).toContain("高管持股变动");
    expect(html).toContain("净减持");
    expect(html).toContain("近一季");
    expect(html).toContain("近一年");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <HolderChangeRankPanel {...base} rawMd="RAW_FALLBACK_MD" />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
