/**
 * TopHoldersPanel — 十大股东面板（Phase 17.37）。
 *
 * 数据来自东财数据中心 F10 域 RPT_F10_EH_HOLDERS（每股每报告期每股东一行，
 * 按报告期降序、期内排名升序）。与 free_holders（十大流通股东）互补：含限售股份。
 * 持股市值已归一亿元；持股比例已是百分数。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

const COLUMNS: FeatureColumn[] = [
  { key: "date", label: "报告期", unit: "date", format: "date" },
  { key: "rank", label: "排名", unit: "count", format: "int" },
  { key: "holder_name", label: "股东名称", unit: "text", format: "text" },
  { key: "shares_type", label: "股份类型", unit: "text", format: "text" },
  { key: "hold_num", label: "持股数量(股)", unit: "股", format: "int" },
  { key: "hold_ratio_pct", label: "持股比例(%)", unit: "percent", format: "float2" },
  { key: "mkt_cap_yi", label: "持股市值(亿)", unit: "亿元", format: "float2" },
  { key: "change", label: "持股变动", unit: "text", format: "text" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  ticker?: string;
}

export default function TopHoldersPanel({ data, rawMd, ticker }: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  const code = (data as { code?: string })?.code || ticker || "";
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-[#D1D4DC] font-medium px-3 pt-2 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#8BC34A]" />
        十大股东（含限售）
        {code && <span className="text-[#787B86] font-normal">{code}</span>}
        {items.length > 0 && (
          <span className="text-[10px] text-[#787B86] font-normal">
            共 {items.length} 条
          </span>
        )}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data}
        rawMd={rawMd ?? ""}
        kind={items.length ? "table" : "raw"}
        emptyText="暂无十大股东数据"
      />
    </div>
  );
}
