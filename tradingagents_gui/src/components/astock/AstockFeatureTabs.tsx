/**
 * AstockFeatureTabs — Tab strip + lazy-loading wrapper for A-stock features.
 *
 * Design (per spec docs/specs/2026-08-26-phase5-astock-data-center.md §4.4):
 * - Lazy: first click triggers the fetch; subsequent switches show cached data.
 * - Race-safe: AbortController cancels in-flight request when the user clicks
 *   another tab before the response arrives.
 * - Only renders for A-share codes (6-digit); hidden for global tickers.
 * - Each feature panel receives { data, raw_md, loading, error }.
 * - Tabs are registered in ASTOCK_FEATURE_TABS (lib/types.ts); the key set must
 *   stay in sync with the backend FEATURE_TABLE (enforced by
 *   tests/test_feature_key_parity.py).
 * - Panels that have a dedicated component render structured data with the
 *   raw_md fallback; anything else falls back to raw_md rendering.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "../../lib/api";
import type {
  AstockFeatureEnvelope,
  AstockFeatureKey,
  ChipDistributionData,
  ConceptBlocksData,
  DragonTigerData,
  FinancialStatementData,
  HotStocksData,
  IndustryComparisonData,
  InsiderTransactionsData,
  LockupExpiryData,
  NorthboundData,
  ProfitForecastData,
} from "../../lib/types";
import { ASTOCK_FEATURE_TABS } from "../../lib/types";
import ChipPanel from "./ChipPanel";
import DragonTigerPanel from "./DragonTigerPanel";
import NorthboundPanel from "./NorthboundPanel";
import ConceptPanel from "./ConceptPanel";
import ProfitForecastPanel from "./ProfitForecastPanel";
import LockupPanel from "./LockupPanel";
import HotStockPanel from "./HotStockPanel";
import FinancialStatementPanel from "./FinancialStatementPanel";
import MarkdownRenderer from "../shared/Markdown";
import IndustryComparisonPanel from "./IndustryComparisonPanel";
import InsiderTransactionsPanel from "./InsiderTransactionsPanel";
import BlockTradePanel from "./BlockTradePanel";
import DividendBonusPanel from "./DividendBonusPanel";
import EarningsForecastPanel from "./EarningsForecastPanel";
import AnalystRatingPanel from "./AnalystRatingPanel";
import ConsensusEstimatePanel from "./ConsensusEstimatePanel";
import InstitutionalHoldPanel from "./InstitutionalHoldPanel";
import HolderPanel from "./HolderPanel";
import StockNoticesPanel from "./StockNoticesPanel";
import ResearchReportsPanel from "./ResearchReportsPanel";
import ShareholderMeetingPanel from "./ShareholderMeetingPanel";
import ValuationPanel from "./ValuationPanel";
import ExecutiveHoldPanel from "./ExecutiveHoldPanel";
import DisclosurePanel from "./DisclosurePanel";
import RelatedTradePanel from "./RelatedTradePanel";
import LendingDetailPanel from "./LendingDetailPanel";
import EarningsReportPanel from "./EarningsReportPanel";
import CoreThemesPanel from "./CoreThemesPanel";
import StockCommentPanel from "../market/StockCommentPanel";
import ConcertedActionPanel from "../market/ConcertedActionPanel";
import StockFundFlowHistPanel from "./StockFundFlowHistPanel";
import MarginStockHistPanel from "./MarginStockHistPanel";
import TopHoldersPanel from "./TopHoldersPanel";
import TickBigTradesPanel from "./TickBigTradesPanel";
import MarketTablePanel, { type MarketTableSpec } from "../market/MarketTablePanel";

// ── helpers ──────────────────────────────────────────────────────────────────

function isAstockCode(ticker: string): boolean {
  let t = ticker.trim().toUpperCase();
  for (const suffix of [".SH", ".SZ", ".BJ", ".SS"]) {
    if (t.endsWith(suffix)) { t = t.slice(0, -suffix.length); break; }
  }
  for (const prefix of ["SH", "SZ", "BJ"]) {
    if (t.startsWith(prefix)) { t = t.slice(prefix.length); break; }
  }
  return /^\d{6}$/.test(t);
}

// ── component ────────────────────────────────────────────────────────────────

interface Props {
  ticker: string;
  date: string;
}

type FeatureCache = Map<AstockFeatureKey, AstockFeatureEnvelope>;

export default function AstockFeatureTabs({ ticker, date }: Props) {
  const [activeTab, setActiveTab] = useState<AstockFeatureKey | null>(null);
  const [cache, setCache] = useState<FeatureCache>(new Map());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchFeature = useCallback(
    async (feature: AstockFeatureKey) => {
      // Cancel any in-flight request
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;

      setLoading(true);
      setError(null);

      try {
        const resp = await api.getAstockFeature(feature, ticker, date, ctrl.signal);
        setCache((prev) => new Map(prev).set(feature, resp));
      } catch (err: any) {
        if (err?.name === "AbortError") return; // cancelled, ignore
        setError(err?.message ?? String(err));
      } finally {
        setLoading(false);
      }
    },
    [ticker, date],
  );

  // Lazy fetch on first tab click
  const handleTabClick = useCallback(
    (key: AstockFeatureKey) => {
      setActiveTab(key);
      if (!cache.has(key)) {
        fetchFeature(key);
      }
    },
    [cache, fetchFeature],
  );

  // Cleanup abort on unmount
  useEffect(() => () => abortRef.current?.abort(), []);

  // Only show tabs for A-share codes
  if (!isAstockCode(ticker)) return null;

  const activeData = activeTab ? cache.get(activeTab) : null;

  return (
    <div className="border-t border-line bg-bg-secondary">
      {/* Tab strip */}
      <div className="flex items-center gap-0 overflow-x-auto border-b border-line px-2">
        {ASTOCK_FEATURE_TABS.map((tab) => {
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => handleTabClick(tab.key)}
              className={`px-3 py-2 text-xs whitespace-nowrap transition-colors ${
                isActive
                  ? "text-accent border-b-2 border-accent"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Feature content */}
      <div style={{ height: 320 }} className="relative">
        {!activeTab ? (
          <div className="flex items-center justify-center h-full text-text-secondary text-xs">
            点击上方标签查看 A 股特色数据
          </div>
        ) : loading && !activeData ? (
          <div className="flex items-center justify-center h-full gap-2 text-text-secondary text-xs">
            <Loader2 size={14} className="animate-spin" />
            正在加载…
          </div>
        ) : error && !activeData ? (
          <div className="flex flex-col items-center justify-center h-full gap-2">
            <span className="text-xs text-down">✕ {error}</span>
            <button
              onClick={() => fetchFeature(activeTab)}
              className="text-xs text-accent hover:underline"
            >
              重试
            </button>
          </div>
        ) : activeData ? (
          <FeatureRenderer feature={activeTab} data={activeData} />
        ) : null}
      </div>
    </div>
  );
}

// ── Feature panel dispatcher ──────────────────────────────────────────────────

function FeatureRenderer({ feature, data }: { feature: AstockFeatureKey; data: AstockFeatureEnvelope }) {
  if (feature === "chip_distribution") {
    return <ChipPanel data={data.data as unknown as ChipDistributionData} rawMd={data.raw_md} />;
  }
  if (feature === "dragon_tiger") {
    return <DragonTigerPanel data={data.data as unknown as DragonTigerData} rawMd={data.raw_md} />;
  }
  if (feature === "northbound_flow") {
    return <NorthboundPanel data={data.data as unknown as NorthboundData} rawMd={data.raw_md} />;
  }
  if (feature === "concept_blocks") {
    return <ConceptPanel data={data.data as unknown as ConceptBlocksData} rawMd={data.raw_md} />;
  }
  if (feature === "profit_forecast") {
    return <ProfitForecastPanel data={data.data as unknown as ProfitForecastData} rawMd={data.raw_md} />;
  }
  if (feature === "lockup_expiry") {
    return <LockupPanel data={data.data as unknown as LockupExpiryData} rawMd={data.raw_md} />;
  }
  if (feature === "hot_stocks") {
    return <HotStockPanel data={data.data as unknown as HotStocksData} rawMd={data.raw_md} />;
  }
  if (feature === "balance_sheet" || feature === "income_statement" || feature === "cashflow") {
    return <FinancialStatementPanel feature={feature} data={data.data as unknown as FinancialStatementData} rawMd={data.raw_md} />;
  }
  if (feature === "industry_comparison") {
    return <IndustryComparisonPanel data={data.data as unknown as IndustryComparisonData} rawMd={data.raw_md} />;
  }
  if (feature === "insider_transactions") {
    return <InsiderTransactionsPanel data={data.data as unknown as InsiderTransactionsData} rawMd={data.raw_md} />;
  }
  // Phase 9: new panels
  if (feature === "block_trade_detail" || feature === "block_trade_industry" || feature === "block_trade_market_stat") {
    return <BlockTradePanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "dividend_bonus") {
    return <DividendBonusPanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "earnings_forecast" || feature === "earnings_express") {
    return <EarningsForecastPanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "analyst_rating") {
    return <AnalystRatingPanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "consensus_estimate") {
    return <ConsensusEstimatePanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  if (feature === "institutional_hold") {
    return <InstitutionalHoldPanel data={data.data} rawMd={data.raw_md} />;
  }
  // Phase 12.02: 持仓股东（一个组件三种形态）
  if (feature === "holder_num") {
    return <HolderPanel mode="num" data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "free_holders") {
    return <HolderPanel mode="free" data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "holder_increase") {
    return <HolderPanel mode="increase" data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "stock_notices") {
    return <StockNoticesPanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "research_reports") {
    return <ResearchReportsPanel data={data.data} rawMd={data.raw_md} />;
  }
  if (feature === "shareholder_meeting") {
    return <ShareholderMeetingPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 15.02: 估值分析 + 高管持股（东财 datacenter，个股级）
  if (feature === "valuation_analysis") {
    return <ValuationPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  if (feature === "executive_hold") {
    return <ExecutiveHoldPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 16.02: 财报预约披露（东财 datacenter，个股级）
  if (feature === "disclosure_appoint") {
    return <DisclosurePanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 16.03: 关联交易（东财 datacenter，个股级）
  if (feature === "related_trade") {
    return <RelatedTradePanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 16.04: 转融通出借明细（东财 datacenter，个股级，冻结历史）
  if (feature === "lending_detail") {
    return <LendingDetailPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 17.04: 业绩报表（东财 datacenter，个股级）
  if (feature === "earnings_report") {
    return <EarningsReportPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 17.05: 核心题材（东财 F10，个股级）
  if (feature === "core_themes") {
    return <CoreThemesPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 17.07: 千股千评（东财 datacenter，个股逐日评测）
  if (feature === "stock_comment") {
    return <StockCommentPanel data={data.data} rawMd={data.raw_md} />;
  }
  // Phase 17.09: 一致行动人（东财 datacenter，个股逐期）
  if (feature === "concerted_action") {
    return <ConcertedActionPanel data={data.data} rawMd={data.raw_md} />;
  }
  // Phase 17.29: 资金流向历史（东财 push2his fflow daykline，个股逐日）
  if (feature === "stock_fund_flow_hist") {
    return <StockFundFlowHistPanel data={data.data} rawMd={data.raw_md} />;
  }
  // Phase 17.34: 个股融资融券历史（东财 rzrq 域个股维度时序）
  if (feature === "margin_stock_hist") {
    return <MarginStockHistPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 17.37: 十大股东（东财 F10 域，含限售，与 free_holders 互补）
  if (feature === "top_holders") {
    return <TopHoldersPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 17.68: 大笔成交复盘（腾讯 T-1 分笔归档）
  if (feature === "tick_big_trades") {
    return <TickBigTradesPanel data={data.data} rawMd={data.raw_md} ticker={data.ticker} />;
  }
  // Phase 15.03: 个股信息聚合面板（财务摘要/股东变动/基金持仓/分红 四节）
  if (feature === "stock_info_panel") {
    const d = (data.data ?? {}) as Record<string, unknown>;
    const sec = (k: string) =>
      ((d[k] as { items?: unknown[] } | undefined)?.items ?? []) as Record<string, unknown>[];
    const total =
      sec("financial").length + sec("shareholder").length + sec("fund").length + sec("dividend").length;
    if (total > 0) {
    const tables: MarketTableSpec[] = [
      {
        title: "财务摘要",
        accent: "#2962FF",
        columns: [
          { key: "metric", label: "指标", unit: "text", format: "text" },
          { key: "value_yi", label: "数值(亿)", unit: "亿元", format: "float2" },
          { key: "yoy_pct", label: "同比", unit: "percent", format: "float2" },
        ],
        items: sec("financial"),
      },
      {
        title: "股东变动",
        accent: "#26A69A",
        columns: [
          { key: "name", label: "股东", unit: "text", format: "text" },
          { key: "change", label: "变动数量", unit: "text", format: "text" },
          { key: "avg_price", label: "交易均价", unit: "text", format: "text" },
          { key: "remaining", label: "剩余股份", unit: "text", format: "text" },
          { key: "period", label: "变动期间", unit: "text", format: "text" },
          { key: "method", label: "变动途径", unit: "text", format: "text" },
        ],
        items: sec("shareholder"),
      },
      {
        title: "基金持仓",
        accent: "#FFA726",
        columns: [
          { key: "name", label: "基金", unit: "text", format: "text" },
          { key: "pct", label: "持股比例", unit: "percent", format: "float2" },
          { key: "value_yi", label: "市值(亿)", unit: "亿元", format: "float2" },
        ],
        items: sec("fund"),
      },
      {
        title: "分红",
        accent: "#E040FB",
        columns: [
          { key: "date", label: "日期", unit: "date", format: "date" },
          { key: "dividend", label: "派息(元)", unit: "元", format: "float2" },
          { key: "status", label: "状态", unit: "text", format: "text" },
        ],
        items: sec("dividend"),
      },
    ];
    return <MarketTablePanel rawMd={data.raw_md} tables={tables} />;
    }
    // 全空时走默认 raw_md 降级（不渲染四张空表）
  }
  // 全市场数据（新股/融资融券/日历/活跃度）不在个股标签栏显示，通过「市场」页面访问
  // All other features: use MarkdownRenderer for raw_md fallback
  return (
    <div className="h-full overflow-y-auto p-3">
      {data.raw_md ? (
        <MarkdownRenderer markdown={data.raw_md} />
      ) : (
        <div className="flex items-center justify-center h-full text-text-secondary text-xs">
          暂无数据
        </div>
      )}
    </div>
  );
}
