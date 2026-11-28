/**
 * Tests for the Phase 17.05 CoreThemesPanel (核心题材，个股 Tab).
 *
 * Must render both sections (boards + themes) when given parser-shaped data,
 * and degrade to markdown when data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import CoreThemesPanel from "../astock/CoreThemesPanel";

describe("CoreThemesPanel", () => {
  const data = {
    boards: {
      items: [
        { board_name: "食品饮料", is_precise: "否", board_rank: 1 },
        { board_name: "MSCI中国", is_precise: "否", board_rank: 14 },
      ],
      total: 2,
    },
    themes: {
      items: [
        {
          keyword: "经营范围",
          classification: "经营范围",
          content: "茅台酒及系列酒的生产与销售;饮料、食品、包装材料的生产、销售;",
        },
      ],
      total: 1,
    },
  };

  it("renders both boards and themes sections", () => {
    const html = renderToStaticMarkup(
      <CoreThemesPanel data={data} rawMd="THEME_RAW_SHOULD_NOT_SHOW" ticker="600519" />,
    );
    expect(html).toContain("核心题材");
    expect(html).toContain("所属板块");
    expect(html).toContain("共 2 个");
    expect(html).toContain("食品饮料");
    expect(html).toContain("MSCI中国");
    expect(html).toContain("经营范围");
    expect(html).toContain("茅台酒及系列酒");
    expect(html).not.toContain("THEME_RAW_SHOULD_NOT_SHOW");
  });

  it("degrades to markdown when data is absent", () => {
    const html = renderToStaticMarkup(<CoreThemesPanel rawMd="THEME_RAW" />);
    expect(html).toContain("THEME_RAW");
  });
});
