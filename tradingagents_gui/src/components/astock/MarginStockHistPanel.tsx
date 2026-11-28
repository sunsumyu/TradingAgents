/**
 * MarginStockHistPanel — 个股融资融券历史面板（Phase 17.34）。
 *
 * 数据来自东财数据中心 rzrq 域 RPTA_WEB_RZRQ_GGMX（个股两融明细，按日期降序）。
 * 金额单位**元**（与 margin_detail 同口径）；占比/涨跌幅已是百分数。
 * 经 FeatureDataTable 渲染（排序 / 分页 / raw 降级内置）。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

const COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "rz_ye", label: "融资余额(元)", unit: "元", format: "float2" },
  { key: "rz_buy", label: "融资买入额(元)", unit: "元", format: "float2" },
  { key: "rz_repay", label: "融资偿还额(元)", unit: "元", format: "float2" },
  { key: "rz_net", label: "融资净买入(元)", unit: "元", format: "signed" },
  { key: "rq_vol", label: "融券余量(股)", unit: "股", format: "int" },
  { key: "rq_ye", label: "融券余额(元)", unit: "元", format: "float2" },
  { key: "rq_sell_vol", label: "融券卖出量(股)", unit: "股", format: "int" },
  { key: "rq_net_sell", label: "融券净卖出(股)", unit: "股", format: "signed" },
  { key: "rzrq_ye", label: "两融余额(元)", unit: "元", format: "float2" },
  { key: "rz_pct", label: "融资余额占比(%)", unit: "percent", format: "float2" },
  { key: "close", label: "收盘价(元)", unit: "元", format: "float2" },
  { key: "chg_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
];

interface Props {
  data?: Record<string, unknown>;
  rawMd?: string;
  ticker?: string;
}

export default function MarginStockHistPanel({ data, rawMd, ticker }: Props) {
  const items = Array.isArray((data as { items?: unknown })?.items)
    ? ((data as { items: Record<string, unknown>[] }).items)
    : [];
  const code = (data as { code?: string })?.code || ticker || "";
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-[#D1D4DC] font-medium px-3 pt-2 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#00BCD4]" />
        个股融资融券历史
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
        emptyText="暂无融资融券历史数据"
      />
    </div>
  );
}
