/**
 * TickBigTradesPanel — 个股大笔成交复盘面板（Phase 17.68）。
 *
 * 数据来自腾讯 T-1 日分笔归档（get_tick_big_trades）：单笔成交额 ≥ 阈值
 * （默认 200 万）的成交按时间倒序呈现——尾盘大单是短线复盘核心素材。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

const COLUMNS: FeatureColumn[] = [
  { key: "time", label: "时间", unit: "text", format: "text" },
  { key: "side", label: "方向", unit: "text", format: "text" },
  { key: "price", label: "价格(元)", unit: "元", format: "float2" },
  { key: "vol", label: "成交量(手)", unit: "count", format: "int" },
  { key: "amount_wan", label: "成交额(万)", unit: "万元", format: "float2" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  ticker?: string;
}

export default function TickBigTradesPanel({ data, rawMd, ticker }: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  const code = (data as { code?: string })?.code || ticker || "";
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-[#D1D4DC] font-medium px-3 pt-2 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#FF5722]" />
        大笔成交复盘（T-1 日，尾盘大单）
        {code && <span className="text-[#787B86] font-normal">{code}</span>}
        {items.length > 0 && (
          <span className="text-[10px] text-[#787B86] font-normal">
            共 {items.length} 笔
          </span>
        )}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText="暂无大笔成交数据"
      />
    </div>
  );
}
