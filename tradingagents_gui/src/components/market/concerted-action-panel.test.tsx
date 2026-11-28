/**
 * Tests for the Phase 17.09 ConcertedActionPanel (一致行动人，市场页 Tab + 个股页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback), show the
 * row count, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ConcertedActionPanel from "./ConcertedActionPanel";

describe("ConcertedActionPanel", () => {
  const data = {
    total: 2,
    items: [
      {
        code: "600679",
        name: "上海凤凰",
        shareholders: "上海市金山区国有资产监督管理委员会,上海金山资本管理集团有限公司",
        rank: "第1,第4",
        hold_shares: 125738629,
        hold_pct: 25.39,
        share_change: 0,
        industry: "摩托车及其他",
        notice_date: "2026-08-31",
        end_date: "2026-06-30",
      },
      {
        code: "600679",
        name: "上海凤凰",
        shareholders: "江苏美乐投资有限公司,王翔宇",
        rank: "第2,第3,第5",
        hold_shares: 89281144,
        hold_pct: 18.02,
        share_change: -99300,
        industry: "摩托车及其他",
        notice_date: "2026-08-31",
        end_date: "2026-06-30",
      },
    ],
  };

  it("renders structured rows by default (no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <ConcertedActionPanel data={data} rawMd="RAW_SHOULD_NOT_SHOW" />,
    );
    expect(html).toContain("一致行动人");
    expect(html).toContain("共 2 条");
    expect(html).toContain("600679");
    expect(html).toContain("上海凤凰");
    expect(html).toContain("第1,第4");
    expect(html).toContain("125738629");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(<ConcertedActionPanel rawMd="RAW_FALLBACK_MD" />);
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
