/**
 * LendingDetailPanel — 转融通个股出借明细面板（Phase 16.04）。
 *
 * 数据来自东财 RPT_REFINANCE_TRAN_DEL（转融券出借余额时序，按交易日降序；
 * 数量万股、余额万元）。转融券业务已于 2024-09-30 终止，本表为冻结历史数据，
 * 面板头部常驻提示。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
  loading?: boolean;
  ticker?: string;
}

const COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "trade_date", label: "交易日期", unit: "date", format: "date" },
  { key: "beg_balance_wan", label: "期初出借(万股)", unit: "万股", format: "float2" },
  { key: "end_balance_wan", label: "期末出借(万股)", unit: "万股", format: "float2" },
  { key: "balance_wan", label: "出借余额(万元)", unit: "万元", format: "float2" },
  { key: "close_price", label: "收盘价", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
];

export default function LendingDetailPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2 flex-wrap">
        <span className="w-1 h-3.5 rounded-full bg-[#78909C]" />
        转融通出借明细
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
        <span className="text-[10px] text-amber-500 font-normal">
          转融券业务已于 2024-09-30 终止，此为历史数据
        </span>
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无出借记录"
      />
    </div>
  );
}
