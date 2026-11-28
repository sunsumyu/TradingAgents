/**
 * Tests for the Phase 17.13/17.14 HsgtHoldPanel (沪深港通持股，市场页 Tab).
 *
 * Must render structured rows (not the raw-markdown fallback) for all four views,
 * show the scope/date meta line, and degrade to markdown when the data is absent.
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HsgtHoldPanel from "./HsgtHoldPanel";

const noop = () => {};

describe("HsgtHoldPanel", () => {
  const boardData = {
    view: "board",
    scope: "行业",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        board: "半导体",
        stock_count: 144,
        shares: 20.98,
        hold_cap: 4524.76,
        add_cap: 2551.43,
        add_amp_pct: 129.3,
        shares_chg_pct: 23.69,
        board_ratio_pct: 3.34,
        max_hold_stock: "北方华创",
        max_hold_cap: 834.5,
        board_cap: 135626.59,
      },
    ],
  };

  const southData = {
    view: "south",
    scope: "港股通(沪)",
    trade_date: "2026-09-30",
    total: 1,
    items: [
      {
        code: "00700",
        name: "腾讯控股",
        close: 431.0,
        change_pct: -0.23,
        shares: 10.79,
        hold_cap: 4652.44,
        total_ratio_pct: 11.86,
        shares_change: -221.12,
        add_cap: -9.48,
        add_amp_pct: -0.2,
        industry: "软件服务",
      },
    ],
  };

  const northData = {
    view: "north",
    scope: "沪股通",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        code: "600519",
        name: "贵州茅台",
        close: 1185.49,
        change_pct: -0.79,
        shares: 0.54,
        org_count: 90,
        hold_cap: 636.75,
        free_ratio_pct: 4.3,
        total_ratio_pct: 4.3,
        board: "白酒Ⅱ",
      },
    ],
  };

  const orgData = {
    view: "org",
    scope: "北向合计",
    trade_date: "2026-06-30",
    total: 1,
    items: [
      {
        org: "香港上海汇丰银行有限公司",
        stock_count: 3036,
        shares: 473.3,
        hold_cap: 15044.47,
        shares_chg_pct: 5.64,
        count_chg_pct: 3.94,
        add_amp_pct: 22.74,
      },
    ],
  };

  it("renders the board view (structured, no raw markdown)", () => {
    const html = renderToStaticMarkup(
      <HsgtHoldPanel
        data={boardData}
        rawMd="RAW_SHOULD_NOT_SHOW"
        view="board"
        boardType="industry"
        channel="002"
        onViewChange={noop}
        onBoardTypeChange={noop}
        onChannelChange={noop}
      />,
    );
    expect(html).toContain("沪深港通持股");
    expect(html).toContain("行业");
    expect(html).toContain("2026-06-30");
    expect(html).toContain("半导体");
    expect(html).toContain("4524.76");
    expect(html).toContain("北方华创");
    expect(html).not.toContain("RAW_SHOULD_NOT_SHOW");
  });

  it("renders the south view", () => {
    const html = renderToStaticMarkup(
      <HsgtHoldPanel
        data={southData}
        rawMd=""
        view="south"
        boardType="industry"
        channel="002"
        onViewChange={noop}
        onBoardTypeChange={noop}
        onChannelChange={noop}
      />,
    );
    expect(html).toContain("00700");
    expect(html).toContain("腾讯控股");
    expect(html).toContain("4652.44");
    expect(html).toContain("软件服务");
  });

  it("renders the north view", () => {
    const html = renderToStaticMarkup(
      <HsgtHoldPanel
        data={northData}
        rawMd=""
        view="north"
        boardType="industry"
        channel="hgt"
        onViewChange={noop}
        onBoardTypeChange={noop}
        onChannelChange={noop}
      />,
    );
    expect(html).toContain("沪股通");
    expect(html).toContain("600519");
    expect(html).toContain("贵州茅台");
    expect(html).toContain("636.75");
    expect(html).toContain("白酒Ⅱ");
  });

  it("renders the org view", () => {
    const html = renderToStaticMarkup(
      <HsgtHoldPanel
        data={orgData}
        rawMd=""
        view="org"
        boardType="industry"
        channel="north"
        onViewChange={noop}
        onBoardTypeChange={noop}
        onChannelChange={noop}
      />,
    );
    expect(html).toContain("北向合计");
    expect(html).toContain("香港上海汇丰银行有限公司");
    expect(html).toContain("15044.47");
  });

  it("degrades to markdown when the data is absent", () => {
    const html = renderToStaticMarkup(
      <HsgtHoldPanel
        rawMd="RAW_FALLBACK_MD"
        view="board"
        boardType="industry"
        channel="002"
        onViewChange={noop}
        onBoardTypeChange={noop}
        onChannelChange={noop}
      />,
    );
    expect(html).toContain("RAW_FALLBACK_MD");
  });
});
