/**
 * MarginMarketHistPanel — 融资融券「市场历史」面板（Phase 17.36）。
 *
 * 数据来自东财数据中心 rzrq 域 RPTA_WEB_RZRQ_LSSH（两融市场历史，沪 4037 日 +
 * 深 4036 日）：融资余额·买卖·净买入 + 融券余量·余额·卖出量 + 两融余额 +
 * 融资余额占比 + 指数联动。金额单位**元**（与 margin_detail/margin_industry 同口径）。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

export type MarginMarketKey = "sh" | "sz" | "total";

export const MARGIN_MARKETS: { key: MarginMarketKey; label: string }[] = [
  { key: "sh", label: "沪证" },
  { key: "sz", label: "深证" },
  { key: "total", label: "全市场" },
];

const COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "rz_ye", label: "融资余额(元)", unit: "元", format: "float2" },
  { key: "rz_buy", label: "融资买入额(元)", unit: "元", format: "float2" },
  { key: "rz_repay", label: "融资偿还额(元)", unit: "元", format: "float2" },
  { key: "rz_net", label: "融资净买入(元)", unit: "元", format: "signed" },
  { key: "rq_vol", label: "融券余量(股)", unit: "股", format: "int" },
  { key: "rq_ye", label: "融券余额(元)", unit: "元", format: "float2" },
  { key: "rq_sell_vol", label: "融券卖出量(股)", unit: "股", format: "int" },
  { key: "rzrq_ye", label: "两融余额(元)", unit: "元", format: "float2" },
  { key: "rz_pct", label: "融资余额占比(%)", unit: "percent", format: "float2" },
  { key: "index_close", label: "指数收盘", unit: "count", format: "float2" },
  { key: "index_chg_pct", label: "指数涨跌幅(%)", unit: "percent", format: "float2" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  market: MarginMarketKey;
  onMarketChange: (m: MarginMarketKey) => void;
}

export default function MarginMarketHistPanel({
  data,
  rawMd,
  market,
  onMarketChange,
}: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2 flex-wrap">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#26A69A]" />
          市场历史
        </div>
        <div className="flex items-center gap-1">
          {MARGIN_MARKETS.map((o) => (
            <button
              key={o.key}
              onClick={() => onMarketChange(o.key)}
              className={
                "px-2 py-0.5 text-[11px] rounded transition-colors " +
                (market === o.key
                  ? "bg-[#26A69A] text-white"
                  : "text-text-muted hover:text-text-primary")
              }
            >
              {o.label}
            </button>
          ))}
        </div>
        <span className="text-[10px] text-[#787B86]">（深证数据滞后一交易日为常态；全市场=含北交所合计）</span>
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText="暂无融资融券市场历史数据"
      />
    </div>
  );
}
