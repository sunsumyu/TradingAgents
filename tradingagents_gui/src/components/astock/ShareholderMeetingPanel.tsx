/**
 * ShareholderMeetingPanel — 股东大会面板（Phase 15.01）。
 *
 * 数据来自东财 RPT_GENERALMEETING_DETAIL（实测 70k+ 页），按公告日降序；
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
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
  { key: "meeting_title", label: "会议名称", unit: "text", format: "text" },
  { key: "meeting_type", label: "类型", unit: "text", format: "text" },
  { key: "equity_record_date", label: "股权登记日", unit: "date", format: "date" },
  { key: "onsite_date", label: "现场会日", unit: "date", format: "date" },
  { key: "web_start_date", label: "网络投票起", unit: "date", format: "date" },
  { key: "web_end_date", label: "网络投票止", unit: "date", format: "date" },
  { key: "notice_date", label: "公告日期", unit: "date", format: "date" },
  { key: "state", label: "状态", unit: "text", format: "text" },
];

export default function ShareholderMeetingPanel({ data, rawMd = "", loading = false, ticker }: Props) {
  const items = (data?.items as unknown[] | undefined) ?? [];
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full bg-[#E040FB]" />
        股东大会
        {items.length ? (
          <span className="text-[10px] text-text-muted font-normal">共 {items.length} 条</span>
        ) : null}
        {ticker ? <span className="text-[10px] text-text-muted font-normal">{ticker}</span> : null}
      </div>
      <FeatureDataTable
        columns={COLUMNS}
        data={data ?? undefined}
        kind={items.length ? "table" : "raw"}
        rawMd={rawMd}
        loading={loading}
        emptyText="暂无股东大会记录"
      />
    </div>
  );
}
