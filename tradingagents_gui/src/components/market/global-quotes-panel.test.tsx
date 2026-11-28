/**
 * GlobalQuotesPanel 测试 — 静态渲染断言（表头 / 行 / 涨跌配色 / 分页文案 / 板块 chips）。
 *
 * 通过 initialData 注入数据，跳过挂载时的网络请求（renderToStaticMarkup
 * 不执行 useEffect），只验证渲染骨架与格式化。
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import GlobalQuotesPanel from "./GlobalQuotesPanel";
import type { GlobalQuotesResponse } from "../../lib/types";

const SAMPLE_HK: GlobalQuotesResponse = {
  items: [
    {
      code: "00700",
      name: "腾讯控股",
      eng_name: "TENCENT",
      board: "main",
      market: "hk",
      currency: "HKD",
      quote_time: "2026/11/13 16:08:22",
      price: 386.6,
      last_close: 398.8,
      open: 393.0,
      high: 395.2,
      low: 385.6,
      volume: 31493353,
      chg: -12.2,
      chg_pct: -3.06,
      amount: 122.51,
      turnover_pct: null,
      pe: 14.12,
      amplitude: 2.41,
      mcap_yi: 35152.16,
      float_mcap_yi: 35152.16,
    },
    {
      code: "00941",
      name: "中国移动",
      eng_name: "CHINA MOBILE",
      board: "main",
      market: "hk",
      currency: "HKD",
      quote_time: "2026/11/13 16:08:22",
      price: 76.4,
      last_close: 75.7,
      open: 75.9,
      high: 77.0,
      low: 75.5,
      volume: 12000000,
      chg: 0.7,
      chg_pct: 0.92,
      amount: 15.2,
      turnover_pct: null,
      pe: 9.5,
      amplitude: 1.98,
      mcap_yi: 16000.0,
      float_mcap_yi: 16000.0,
    },
  ],
  total: 2,
  page: 1,
  page_size: 100,
  breadth: { up: 1, down: 1, flat: 0 },
  as_of: "2026-11-15 14:00:00",
  source: "腾讯",
  market: "hk",
};

describe("GlobalQuotesPanel 港股 (Phase 17.37)", () => {
  it("renders the quote table with breadth and pagination", () => {
    const html = renderToStaticMarkup(
      <GlobalQuotesPanel market="hk" initialData={SAMPLE_HK} />,
    );
    expect(html).toContain("腾讯控股");
    expect(html).toContain("中国移动");
    expect(html).toContain("00700");
    expect(html).toContain("386.6");
    expect(html).toContain("-3.06%");
    expect(html).toContain("涨 1");
    expect(html).toContain("跌 1");
    expect(html).toContain("共 2 只（港元）");
    expect(html).toContain("主板");
    expect(html).toContain("牛熊证");
    expect(html).toContain("TENCENT");
  });

  it("hides turnover column for hk market", () => {
    const html = renderToStaticMarkup(
      <GlobalQuotesPanel market="hk" initialData={SAMPLE_HK} />,
    );
    expect(html).not.toContain(">换手率<");
  });
});

const SAMPLE_US: GlobalQuotesResponse = {
  ...SAMPLE_HK,
  market: "us",
  total: 1,
  items: [
    {
      ...SAMPLE_HK.items[0],
      code: "AAPL",
      name: "苹果",
      eng_name: "Apple Inc.",
      currency: "USD",
      price: 356.27,
      chg: 1.39,
      chg_pct: 0.39,
      amount: 143.19,
      turnover_pct: 0.28,
      pe: 39.67,
      mcap_yi: 51741.49,
    },
  ],
};

describe("GlobalQuotesPanel 美股 (Phase 17.37)", () => {
  it("renders turnover column and us boards", () => {
    const html = renderToStaticMarkup(
      <GlobalQuotesPanel market="us" initialData={SAMPLE_US} />,
    );
    expect(html).toContain("苹果");
    expect(html).toContain("AAPL");
    expect(html).toContain("0.28%");
    expect(html).toContain("NASDAQ");
    expect(html).toContain("NYSE");
    expect(html).toContain("共 1 只（美元）");
    expect(html).toContain("Apple Inc.");
  });
});
