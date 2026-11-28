/**
 * FundFlowPanel — 板块资金流面板（Phase 12.01；Phase 17.29 增「大盘」子页签；
 * Phase 17.35 增「个股」子页签——push2 clist 个股当日资金流排名，17.08 留档复测恢复）。
 *
 * 行业 / 概念 / 大盘 / 个股四个子页签。行业/概念数据来自东财 datacenter 资金流报表
 * （`industry_fund_flow` / `concept_fund_flow`，某交易日主力净流入排名）；
 * 大盘数据来自东财 push2his `fflow/daykline`（`market_fund_flow_hist`，
 * 沪/深逐日主力净流入时序，金额已归一亿元）；个股数据来自 push2 clist
 * （`stock_fund_flow_rank`，全市场当日主力/超大单/大单/中单/小单净流入排名，亿元）。
 * 经 `FeatureDataTable` 渲染（工单 05 通用表）：排序 / 分页 / raw 降级内置。
 */

import { useState } from "react";
import { FeatureDataTable } from "../shared/GenericDataTable";
import type { FeatureColumn } from "../../lib/types";

interface Props {
  industry?: Record<string, unknown> | null;
  concept?: Record<string, unknown> | null;
  industryRawMd?: string;
  conceptRawMd?: string;
  /** Phase 17.29 批次：market_fund_flow_hist 结构化数据（沪/深逐日主力净流入） */
  market?: Record<string, unknown> | null;
  marketRawMd?: string;
  /** Phase 17.35 批次：stock_fund_flow_rank 结构化数据（个股当日资金流排名） */
  stock?: Record<string, unknown> | null;
  stockRawMd?: string;
  /** Phase 17.40 批次：board_fund_flow_hist 结构化数据（板块资金流历史时序） */
  boardHist?: Record<string, unknown> | null;
  boardHistRawMd?: string;
  boardHistKind?: "industry" | "concept";
  boardHistName?: string;
  onBoardHistKindChange?: (k: "industry" | "concept") => void;
  onBoardHistNameChange?: (name: string) => void;
  loading?: boolean;
}

const COLUMNS: FeatureColumn[] = [
  { key: "board_name", label: "板块", unit: "text", format: "text" },
  { key: "change_pct", label: "涨跌幅", unit: "percent", format: "float2" },
  { key: "net_inflow_yi", label: "主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "net_inflow_pct", label: "主力净占比", unit: "percent", format: "float2" },
  { key: "super_deal_yi", label: "超大单(亿)", unit: "亿元", format: "float2" },
  { key: "big_deal_yi", label: "大单(亿)", unit: "亿元", format: "float2" },
  { key: "mid_deal_yi", label: "中单(亿)", unit: "亿元", format: "float2" },
  { key: "small_deal_yi", label: "小单(亿)", unit: "亿元", format: "float2" },
  { key: "lead_stock", label: "领涨股", unit: "text", format: "text" },
];

type SubTab = "industry" | "concept" | "market" | "stock" | "boardhist";

const STOCK_RANK_COLUMNS: FeatureColumn[] = [
  { key: "code", label: "代码", unit: "text", format: "text" },
  { key: "name", label: "名称", unit: "text", format: "text" },
  { key: "price", label: "最新价(元)", unit: "元", format: "float2" },
  { key: "change_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
  { key: "main_yi", label: "主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "main_pct", label: "主力净占比(%)", unit: "percent", format: "float2" },
  { key: "super_yi", label: "超大单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "super_pct", label: "超大单净占比(%)", unit: "percent", format: "float2" },
  { key: "big_yi", label: "大单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "big_pct", label: "大单净占比(%)", unit: "percent", format: "float2" },
  { key: "mid_yi", label: "中单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "mid_pct", label: "中单净占比(%)", unit: "percent", format: "float2" },
  { key: "small_yi", label: "小单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "small_pct", label: "小单净占比(%)", unit: "percent", format: "float2" },
];

const MARKET_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "sh_main_net_yi", label: "上证主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "sh_main_pct", label: "上证主力净占比", unit: "percent", format: "float2" },
  { key: "sh_close", label: "上证收盘", unit: "count", format: "float2" },
  { key: "sh_change_pct", label: "上证涨跌幅", unit: "percent", format: "float2" },
  { key: "sz_main_net_yi", label: "深证主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "sz_main_pct", label: "深证主力净占比", unit: "percent", format: "float2" },
  { key: "sz_close", label: "深证收盘", unit: "count", format: "float2" },
  { key: "sz_change_pct", label: "深证涨跌幅", unit: "percent", format: "float2" },
];

/** Phase 17.40: 板块资金流历史（board_fund_flow_hist，13 列，与个股/大盘历史同构）。 */
export const BOARD_HIST_COLUMNS: FeatureColumn[] = [
  { key: "date", label: "日期", unit: "date", format: "date" },
  { key: "index_close", label: "板块指数收盘", unit: "count", format: "float2" },
  { key: "chg_pct", label: "涨跌幅(%)", unit: "percent", format: "float2" },
  { key: "main_yi", label: "主力净流入(亿)", unit: "亿元", format: "float2" },
  { key: "main_pct", label: "主力净占比(%)", unit: "percent", format: "float2" },
  { key: "super_yi", label: "超大单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "super_pct", label: "超大单净占比(%)", unit: "percent", format: "float2" },
  { key: "big_yi", label: "大单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "big_pct", label: "大单净占比(%)", unit: "percent", format: "float2" },
  { key: "mid_yi", label: "中单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "mid_pct", label: "中单净占比(%)", unit: "percent", format: "float2" },
  { key: "small_yi", label: "小单净流入(亿)", unit: "亿元", format: "float2" },
  { key: "small_pct", label: "小单净占比(%)", unit: "percent", format: "float2" },
];

export default function FundFlowPanel({
  industry,
  concept,
  industryRawMd = "",
  conceptRawMd = "",
  market,
  marketRawMd = "",
  stock,
  stockRawMd = "",
  boardHist,
  boardHistRawMd = "",
  boardHistKind = "industry",
  boardHistName = "半导体",
  onBoardHistKindChange,
  onBoardHistNameChange,
  loading = false,
}: Props) {
  const [subTab, setSubTab] = useState<SubTab>("industry");
  const [boardInput, setBoardInput] = useState(boardHistName);

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-3 px-3 pt-2">
        <div className="text-[12px] text-text-primary font-medium flex items-center gap-2">
          <span className="w-1 h-3.5 rounded-full bg-[#2962FF]" />
          板块资金流
        </div>
        <div className="flex gap-1">
          {(
            [
              ["industry", "行业"],
              ["concept", "概念"],
              ["market", "大盘"],
              ["stock", "个股"],
              ["boardhist", "板块历史"],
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
      <div className="flex-1 min-h-0 flex flex-col">
        {subTab === "boardhist" && (
          <div className="flex items-center gap-2 px-3 py-1.5 flex-wrap flex-shrink-0">
            <div className="flex items-center gap-1">
              {(
                [
                  ["industry", "行业"],
                  ["concept", "概念"],
                ] as ["industry" | "concept", string][]
              ).map(([k, label]) => (
                <button
                  key={k}
                  onClick={() => onBoardHistKindChange?.(k)}
                  className={`px-2 py-0.5 text-[11px] rounded transition-colors ${
                    boardHistKind === k
                      ? "bg-[#2962FF] text-white"
                      : "text-text-secondary hover:text-text-primary"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <input
              value={boardInput}
              onChange={(e) => setBoardInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") onBoardHistNameChange?.(boardInput.trim());
              }}
              onBlur={() => {
                const t = boardInput.trim();
                if (t && t !== boardHistName) onBoardHistNameChange?.(t);
              }}
              placeholder="板块名称，如 半导体"
              className="w-40 px-2 py-1 text-[11px] rounded bg-[#131722] border border-[#1E222D] text-[#D1D4DC] placeholder:text-[#4C525E] outline-none focus:border-[#2962FF]"
            />
            <span className="text-[10px] text-[#787B86]">回车 / 失焦确认（东财行业/概念体系模糊匹配）</span>
          </div>
        )}
        <div className="flex-1 min-h-0">
        {subTab === "industry" ? (
          <FeatureDataTable
            columns={COLUMNS}
            data={industry ?? undefined}
            rawMd={industryRawMd}
            loading={loading}
            emptyText="暂无行业资金流数据"
          />
        ) : subTab === "concept" ? (
          <FeatureDataTable
            columns={COLUMNS}
            data={concept ?? undefined}
            rawMd={conceptRawMd}
            loading={loading}
            emptyText="暂无概念资金流数据"
          />
        ) : subTab === "stock" ? (
          <FeatureDataTable
            columns={STOCK_RANK_COLUMNS}
            data={stock ?? undefined}
            rawMd={stockRawMd}
            loading={loading}
            emptyText="暂无个股资金流排名数据"
          />
        ) : subTab === "boardhist" ? (
          <FeatureDataTable
            columns={BOARD_HIST_COLUMNS}
            data={boardHist ?? undefined}
            rawMd={boardHistRawMd}
            loading={loading}
            emptyText="暂无板块资金流历史数据"
          />
        ) : (
          <FeatureDataTable
            columns={MARKET_COLUMNS}
            data={market ?? undefined}
            rawMd={marketRawMd}
            loading={loading}
            emptyText="暂无大盘资金流数据"
          />
        )}
        </div>
      </div>
    </div>
  );
}
