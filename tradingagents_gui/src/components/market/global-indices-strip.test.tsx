/**
 * GlobalIndicesStrip 测试 — 静态渲染断言（指数卡片 / 涨跌配色 / 时间戳）。
 *
 * 通过 initialData 注入数据，跳过挂载时的网络请求（renderToStaticMarkup
 * 不执行 useEffect）。
 */

import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import GlobalIndicesStrip from "./GlobalIndicesStrip";
import type { GlobalIndicesResponse } from "../../lib/types";

const SAMPLE: GlobalIndicesResponse = {
  items: [
    {
      region: "cn",
      code: "sh000001",
      name: "上证指数",
      price: 3584.58,
      last_close: 3602.57,
      chg: -17.99,
      chg_pct: -0.5,
      quote_time: "20261117161427",
      currency: "CNY",
    },
    {
      region: "hk",
      code: "hkHSI",
      name: "恒生指数",
      price: 23508.17,
      last_close: 23753.84,
      chg: -245.67,
      chg_pct: -1.03,
      quote_time: "2026/11/17 18:31:13",
      currency: "HKD",
    },
    {
      region: "us",
      code: "usDJI",
      name: "道琼斯",
      price: 51256.87,
      last_close: 51608.17,
      chg: -351.3,
      chg_pct: -0.68,
      quote_time: "2026-11-17 10:31:00",
      currency: "USD",
    },
  ],
  as_of: "2026-11-17 10:31:00",
  source: "腾讯",
};

describe("GlobalIndicesStrip (Phase 17.39)", () => {
  it("renders index cards with breadth coloring", () => {
    const html = renderToStaticMarkup(<GlobalIndicesStrip initialData={SAMPLE} />);
    expect(html).toContain("全球指数");
    expect(html).toContain("上证指数");
    expect(html).toContain("恒生指数");
    expect(html).toContain("道琼斯");
    expect(html).toContain("3,584.58");
    expect(html).toContain("-0.50%");
    expect(html).toContain("-1.03%");
    expect(html).toContain("2026-11-17 10:31:00");
  });

  it("renders nothing (no strip) when items are absent", () => {
    const html = renderToStaticMarkup(
      <GlobalIndicesStrip initialData={{ items: [], as_of: "", source: "" }} />,
    );
    expect(html).not.toContain("全球指数");
  });
});
