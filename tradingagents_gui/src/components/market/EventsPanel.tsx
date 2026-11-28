/**
 * EventsPanel — 公司大事面板（Phase 16.01）。
 *
 * 两个子页签，数据来自东财数据中心（均实测核实）：
 *   - 重大合同（major_contract）：RPTA_WEB_ZDHT_LIST（按披露日降序，金额亿元）
 *   - 并购重组（mna_activity）：RPTA_WEB_BGCZMX（按最新公告日降序，金额万元）
 *
 * 经 `FeatureDataTable` 渲染（排序 / 分页 / raw 降级内置）。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  contract?: Record<string, unknown> | null;
  mna?: Record<string, unknown> | null;
  contractRawMd?: string;
  mnaRawMd?: string;
  loading?: boolean;
}

const CONTRACT_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "contract_type", label: "合同类型", unit: "text", format: "text" },
  { key: "contract_name", label: "合同名称", unit: "text", format: "text" },
  { key: "counterparty", label: "对手方", unit: "text", format: "text" },
  { key: "counterparty_rel", label: "对手方关系", unit: "text", format: "text" },
  { key: "signatory", label: "签约方", unit: "text", format: "text" },
  { key: "signatory_rel", label: "签约方关系", unit: "text", format: "text" },
  { key: "amount_yi", label: "合同金额(亿)", unit: "亿元", format: "float2" },
  { key: "notice_date", label: "披露日期", unit: "date", format: "date" },
];

const MNA_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "简称", unit: "text", format: "text" },
  { key: "target_asset", label: "标的资产", unit: "text", format: "text" },
  { key: "target_party", label: "标的方", unit: "text", format: "text" },
  { key: "acquirer", label: "受让方", unit: "text", format: "text" },
  { key: "object_type", label: "标的类型", unit: "text", format: "text" },
  { key: "amount_wan", label: "交易金额(万元)", unit: "万元", format: "float2" },
  { key: "progress", label: "进度", unit: "text", format: "text" },
  { key: "transfer_method", label: "转让方式", unit: "text", format: "text" },
  { key: "first_notice_date", label: "首次公告日", unit: "date", format: "date" },
  { key: "notice_date", label: "最新公告日", unit: "date", format: "date" },
];

type SubTab = "contract" | "mna";

export default function EventsPanel({
  contract,
  mna,
  contractRawMd = "",
  mnaRawMd = "",
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("contract");

  const conf: Record<
    SubTab,
    { data?: Record<string, unknown> | null; rawMd: string; cols: FeatureColumn[]; empty: string }
  > = {
    contract: { data: contract, rawMd: contractRawMd, cols: CONTRACT_COLUMNS, empty: "暂无重大合同数据" },
    mna: { data: mna, rawMd: mnaRawMd, cols: MNA_COLUMNS, empty: "暂无并购重组数据" },
  };
  const c = conf[subTab];
  const items = (c.data?.items as unknown[] | undefined) ?? [];

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#EC407A]" />
          公司大事
        </div>
        <div className="flex gap-1">
          {(
            [
              ["contract", "重大合同"],
              ["mna", "并购重组"],
            ] as [SubTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setSubTab(key)}
              className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                subTab === key
                  ? "bg-bg-hover text-text-primary"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="flex-1 min-h-0">
        <FeatureDataTable
          columns={c.cols}
          data={c.data ?? undefined}
          kind={items.length ? "table" : "raw"}
          rawMd={c.rawMd}
          loading={loading}
          emptyText={c.empty}
        />
      </div>
    </div>
  );
}
