/**
 * HkIpoPanel — 港股新股面板（Phase 12.06 / 工单 08 换源 aastocks）。
 *
 * 后端 `hk_ipo`（`_parse_hk_ipo`）返回双分区：
 *   { subscribing: [...招股中], listed: [...近期已上市], items, total }
 * 此前仅按 raw markdown 渲染；本面板按两分区结构化展示。
 */

import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  data?: Record<string, unknown> | null;
  rawMd?: string;
}

const SUBSCRIBING_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "名称", unit: "text", format: "text" },
  { key: "industry", label: "行业", unit: "text", format: "text" },
  { key: "price_range", label: "招股价(港元)", unit: "text", format: "text" },
  { key: "lot_size", label: "每手股数", unit: "count", format: "int" },
  { key: "entry_fee", label: "入场费(港元)", unit: "元", format: "float2" },
  { key: "deadline", label: "招股截止日", unit: "date", format: "date" },
  { key: "listing_date", label: "上市日期", unit: "date", format: "date" },
];

const LISTED_COLUMNS: FeatureColumn[] = [
  { key: "listing_date", label: "上市日期", unit: "date", format: "date" },
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "名称", unit: "text", format: "text" },
  { key: "offer_price", label: "上市价(港元)", unit: "元", format: "float2" },
  { key: "oversubscription", label: "超额倍数", unit: "ratio", format: "float2" },
];

function section(title: string, accent: string, columns: FeatureColumn[], items: unknown[], rawMd: string) {
  return (
    <div className="mb-4">
      <div className="text-[12px] text-text-primary font-medium px-3 pt-3 flex items-center gap-2">
        <span className="w-1 h-3.5 rounded-full" style={{ backgroundColor: accent }} />
        {title}
        <span className="text-[10px] text-text-muted font-normal">共 {items.length} 只</span>
      </div>
      <FeatureDataTable
        columns={columns}
        data={{ items: items as Record<string, unknown>[] }}
        rawMd={rawMd}
        emptyText="暂无数据"
      />
    </div>
  );
}

export default function HkIpoPanel({ data, rawMd = "" }: Props) {
  const subscribing = (data?.subscribing as unknown[] | undefined) ?? [];
  const listed = (data?.listed as unknown[] | undefined) ?? [];

  if (!subscribing.length && !listed.length) {
    return (
      <div className="h-full min-h-0">
        <FeatureDataTable
          columns={[]}
          data={data ?? undefined}
          kind="raw"
          rawMd={rawMd}
          emptyText="暂无港股新股数据"
        />
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto" data-testid="hk-ipo-panel">
      {section("招股中", "#2962FF", SUBSCRIBING_COLUMNS, subscribing, rawMd)}
      {section("近期已上市", "#26A69A", LISTED_COLUMNS, listed, rawMd)}
    </div>
  );
}
