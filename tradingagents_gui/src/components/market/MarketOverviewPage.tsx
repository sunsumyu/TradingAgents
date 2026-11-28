/**
 * MarketOverviewPage — 市场全局数据页面（对标通达信「市场」菜单）。
 *
 * 页面 Shell 容器架构：
 * ┌────────────────────────────────────────────────────────┐
 * │ [行情] [全景] [新股] [融资] [日历] [龙虎] ... (二级 Tab) │
 * ├────────────────────────────────────────────────────────┤
 * │  - 行情: StockListPanel                                │
 * │  - 全景: MarketOverviewDashboard                       │
 * │  - 其他二级 Tab: MarketSecondaryTabs                   │
 * └────────────────────────────────────────────────────────┘
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";
import type {
  MarketOverviewData,
  IndexTrend,
  AstockFeatureEnvelope,
} from "../../lib/types";
import { api } from "../../lib/api";
import { useMarketDataStore } from "../../stores/useMarketDataStore";
import { useAnalysisStore } from "../../stores/useAnalysisStore";
import { useConfigStore } from "../../stores/useConfigStore";
import StockListPanel from "./StockListPanel";
import MarketOverviewDashboard from "./MarketOverviewDashboard";
import MarketSecondaryTabs from "./MarketSecondaryTabs";

const REFRESH_INTERVAL = 30_000; // 30 seconds

export type MarketTab =
  | "stocklist"
  | "overview"
  | "ipo"
  | "margin"
  | "calendar"
  | "dragon"
  | "lhbstats"
  | "block_trade"
  | "dividend"
  | "earnings"
  | "analyst"
  | "institutional"
  | "fundflow"
  | "pledge"
  | "buyback"
  | "insider"
  | "convert"
  | "survey"
  | "reference"
  | "neeq"
  | "futures"
  | "hk"
  | "us"
  | "stats"
  | "fund"
  | "chain"
  | "industry"
  | "macro"
  | "goodwill"
  | "refinance"
  | "events"
  | "wealth"
  | "options"
  | "lending"
  | "suspend"
  | "invest"
  | "limitpool"
  | "stockcomment"
  | "indexconst"
  | "concerted"
  | "changerank"
  | "hsgt"
  | "nationalhold"
  | "hsghold"
  | "insthold"
  | "sharelift"
  | "holdernum"
  | "ipoyield"
  | "lhbb";

export const MARKET_TABS: { key: MarketTab; label: string }[] = [
  { key: "stocklist", label: "行情" },
  { key: "overview", label: "全景" },
  { key: "ipo", label: "新股" },
  { key: "margin", label: "融资" },
  { key: "calendar", label: "日历" },
  { key: "dragon", label: "龙虎" },
  { key: "lhbstats", label: "龙虎统计" },
  { key: "lhbb", label: "营业部" },
  { key: "block_trade", label: "大宗" },
  { key: "dividend", label: "增发" },
  { key: "earnings", label: "财报" },
  { key: "analyst", label: "价值" },
  { key: "institutional", label: "机构" },
  { key: "fundflow", label: "资金" },
  { key: "pledge", label: "质押" },
  { key: "buyback", label: "回购" },
  { key: "insider", label: "增减持" },
  { key: "convert", label: "转债" },
  { key: "goodwill", label: "商誉" },
  { key: "refinance", label: "再融资" },
  { key: "events", label: "大事" },
  { key: "wealth", label: "理财" },
  { key: "options", label: "期权" },
  { key: "lending", label: "转融通" },
  { key: "suspend", label: "停复牌" },
  { key: "invest", label: "公司投资" },
  { key: "limitpool", label: "涨停板" },
  { key: "stockcomment", label: "千股千评" },
  { key: "indexconst", label: "指数成分" },
  { key: "concerted", label: "一致行动" },
  { key: "changerank", label: "增减持榜" },
  { key: "hsgt", label: "沪深港通" },
  { key: "nationalhold", label: "国家队" },
  { key: "hsghold", label: "港通持股" },
  { key: "insthold", label: "机构持仓股" },
  { key: "sharelift", label: "限售解禁" },
  { key: "holdernum", label: "股东户数" },
  { key: "ipoyield", label: "打新收益" },
  { key: "stats", label: "统计" },
  { key: "survey", label: "调研" },
  { key: "reference", label: "备查" },
  { key: "neeq", label: "三板" },
  { key: "futures", label: "股指" },
  { key: "hk", label: "港股" },
  { key: "us", label: "美股" },
  { key: "fund", label: "基金" },
  { key: "chain", label: "产业" },
  { key: "industry", label: "行业" },
  { key: "macro", label: "宏观" },
];

export default function MarketOverviewPage() {
  const [activeTab, setActiveTab] = useState<MarketTab>("overview");
  const [data, setData] = useState<MarketOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedStock, setSelectedStock] = useState<{ code: string; name: string } | null>(null);
  const [stockTrends, setStockTrends] = useState<IndexTrend[]>([]);
  const abortRef = useRef<AbortController | null>(null);

  const fetchMarketData = useMarketDataStore((s) => s.fetchMarketData);
  const navigateTo = useAnalysisStore((s) => s.navigateTo);

  // Cache for global features (lazy loaded per tab)
  const [globalCache, setGlobalCache] = useState<Map<string, AstockFeatureEnvelope>>(new Map());

  const fetchData = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      const resp = await api.getMarketOverview(ctrl.signal);
      setData(resp);
      setError(null);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setError(err?.message ?? String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchGlobalFeature = useCallback(
    async (feature: string) => {
      if (globalCache.has(feature)) return;
      try {
        const resp = await api.getAstockFeature(feature, "000000", new Date().toISOString().slice(0, 10));
        setGlobalCache((prev) => new Map(prev).set(feature, resp));
      } catch (err) {
        // Silently fail — panel will show raw_md fallback
      }
    },
    [globalCache],
  );

  const fetchGlobalFeatureParams = useCallback(
    async (feature: string, params: Record<string, unknown>) => {
      try {
        const resp = await api.getAstockFeature(
          feature,
          "000000",
          new Date().toISOString().slice(0, 10),
          undefined,
          params,
        );
        setGlobalCache((prev) => new Map(prev).set(feature, resp));
      } catch (err) {
        // Silently fail — panel will show raw_md fallback
      }
    },
    [],
  );

  // Fetch overview on mount
  useEffect(() => {
    fetchData();
    const timer = setInterval(fetchData, REFRESH_INTERVAL);
    return () => {
      clearInterval(timer);
      abortRef.current?.abort();
    };
  }, [fetchData]);

  // Lazy-load global feature when tab is activated
  useEffect(() => {
    if (activeTab === "ipo") {
      fetchGlobalFeature("ipo_declaration");
      fetchGlobalFeature("ipo_listing");
    } else if (activeTab === "margin") {
      fetchGlobalFeature("margin_detail");
      fetchGlobalFeature("margin_market_stat");
      fetchGlobalFeature("margin_industry");
      fetchGlobalFeature("margin_board_interval");
      fetchGlobalFeature("margin_market_hist");
    } else if (activeTab === "calendar") {
      fetchGlobalFeature("investment_calendar");
    } else if (activeTab === "dragon") {
      fetchGlobalFeature("seat_activity");
      fetchGlobalFeature("stock_activity");
    } else if (activeTab === "block_trade") {
      fetchGlobalFeature("block_trade_detail");
      fetchGlobalFeature("block_trade_industry");
      fetchGlobalFeature("block_trade_market_stat");
    } else if (activeTab === "dividend") {
      fetchGlobalFeature("dividend_bonus");
    } else if (activeTab === "earnings") {
      fetchGlobalFeature("earnings_forecast");
      fetchGlobalFeature("earnings_express");
    } else if (activeTab === "analyst") {
      fetchGlobalFeature("analyst_rating");
      fetchGlobalFeature("consensus_estimate");
    } else if (activeTab === "institutional") {
      fetchGlobalFeature("institutional_hold");
    } else if (activeTab === "fundflow") {
      fetchGlobalFeature("industry_fund_flow");
      fetchGlobalFeature("concept_fund_flow");
      fetchGlobalFeature("market_fund_flow_hist");
      fetchGlobalFeature("stock_fund_flow_rank");
      fetchGlobalFeature("board_fund_flow_hist");
    } else if (activeTab === "lhbstats") {
      fetchGlobalFeature("lhb_org_daily");
      fetchGlobalFeature("lhb_org_seat");
      fetchGlobalFeature("lhb_stock_statistic");
    } else if (activeTab === "lhbb") {
      fetchGlobalFeature("lhb_seat_daily");
      fetchGlobalFeature("lhb_seat_statistic");
      fetchGlobalFeature("lhb_seat_return");
    } else if (activeTab === "pledge") {
      fetchGlobalFeature("pledge_market");
      fetchGlobalFeature("pledge_industry");
      fetchGlobalFeature("pledge_stock");
    } else if (activeTab === "buyback") {
      fetchGlobalFeature("buyback");
    } else if (activeTab === "insider") {
      fetchGlobalFeature("insider_change_chart");
    } else if (activeTab === "convert") {
      fetchGlobalFeature("convert_bond_list");
    } else if (activeTab === "goodwill") {
      fetchGlobalFeature("goodwill_market");
      fetchGlobalFeature("goodwill_industry");
      fetchGlobalFeature("goodwill_stock");
      fetchGlobalFeature("goodwill_predict");
      fetchGlobalFeature("shareholder_meeting");
    } else if (activeTab === "refinance") {
      fetchGlobalFeature("seo_detail");
      fetchGlobalFeature("rights_issue");
      fetchGlobalFeature("valuation_analysis");
      fetchGlobalFeature("executive_hold");
    } else if (activeTab === "events") {
      fetchGlobalFeature("major_contract");
      fetchGlobalFeature("mna_activity");
    } else if (activeTab === "wealth") {
      fetchGlobalFeature("wealth_mgmt");
      fetchGlobalFeature("wealth_mgmt_stat");
      fetchGlobalFeature("disclosure_appoint");
    } else if (activeTab === "options") {
      fetchGlobalFeature("option_billboard");
      fetchGlobalFeature("related_trade");
    } else if (activeTab === "lending") {
      fetchGlobalFeature("lending_monthly");
      fetchGlobalFeature("lending_rate");
      fetchGlobalFeature("lending_detail");
    } else if (activeTab === "suspend") {
      fetchGlobalFeature("suspend_resume");
      fetchGlobalFeature("stock_investment");
    } else if (activeTab === "invest") {
      fetchGlobalFeature("stock_investment");
    } else if (activeTab === "limitpool") {
      fetchGlobalFeature("zt_pool");
      fetchGlobalFeature("dt_pool");
      fetchGlobalFeature("zb_pool");
      fetchGlobalFeature("qs_pool");
      fetchGlobalFeature("cx_pool");
    } else if (activeTab === "stockcomment") {
      fetchGlobalFeature("stock_comment");
    } else if (activeTab === "concerted") {
      fetchGlobalFeature("concerted_action");
    } else if (activeTab === "survey") {
      fetchGlobalFeature("survey_interaction");
      fetchGlobalFeature("org_survey");
    } else if (activeTab === "reference") {
      fetchGlobalFeature("company_name_changes");
      fetchGlobalFeature("st_changes");
    } else if (activeTab === "neeq") {
      fetchGlobalFeature("neeq_abnormal_trade");
    } else if (activeTab === "futures") {
      fetchGlobalFeature("futures_position");
    } else if (activeTab === "hk") {
      fetchGlobalFeature("hk_ipo");
    } else if (activeTab === "us") {
      fetchGlobalFeature("us_ipo");
    } else if (activeTab === "stats") {
      fetchGlobalFeature("market_statistics");
      fetchGlobalFeature("stock_trade_statistic");
    } else if (activeTab === "fund") {
      fetchGlobalFeature("fund_purchase");
      fetchGlobalFeature("fund_announcement");
      fetchGlobalFeature("fund_scale");
      fetchGlobalFeature("fund_open_info");
    } else if (activeTab === "chain") {
      fetchGlobalFeature("industry_chain_categories");
      fetchGlobalFeature("industry_chain_chains");
    } else if (activeTab === "industry") {
      fetchGlobalFeature("industry_list");
      fetchGlobalFeature("industry_commodity");
    } else if (activeTab === "macro") {
      fetchGlobalFeature("macro_gdp");
      fetchGlobalFeature("macro_cpi");
      fetchGlobalFeature("macro_pmi");
      fetchGlobalFeature("macro_rrr");
      fetchGlobalFeature("macro_credit");
      fetchGlobalFeature("macro_supply");
      fetchGlobalFeature("macro_retail");
      fetchGlobalFeature("macro_industrial");
      fetchGlobalFeature("macro_investment");
      fetchGlobalFeature("macro_customs");
      fetchGlobalFeature("macro_reserves");
      fetchGlobalFeature("macro_fiscal_income");
      fetchGlobalFeature("macro_tax");
      fetchGlobalFeature("macro_boom_index");
      fetchGlobalFeature("macro_consumer_confidence");
      fetchGlobalFeature("macro_goods_index");
      fetchGlobalFeature("macro_forex_deposit");
      fetchGlobalFeature("macro_forex_loan");
      fetchGlobalFeature("macro_fdi");
      fetchGlobalFeature("macro_house_price");
      fetchGlobalFeature("macro_lpr");
      fetchGlobalFeature("macro_treasury_yield");
      fetchGlobalFeature("macro_oil_price");
      fetchGlobalFeature("macro_oil_adjust");
      fetchGlobalFeature("macro_ppi");
      fetchGlobalFeature("macro_overview");
    } else if (activeTab === "changerank") {
      fetchGlobalFeature("holder_change_summary");
      fetchGlobalFeatureParams("holder_change_rank", {
        kind: "shareholder",
        direction: "increase",
        period: "1",
      });
    } else if (activeTab === "hsgt") {
      fetchGlobalFeatureParams("hsgt_flow", {
        view: "history",
        channel: "north",
        period: "d",
      });
    } else if (activeTab === "nationalhold") {
      fetchGlobalFeatureParams("national_hold", { view: "summary" });
    } else if (activeTab === "hsghold") {
      fetchGlobalFeatureParams("hsgt_hold", { view: "board", board_type: "industry" });
    } else if (activeTab === "insthold") {
      fetchGlobalFeatureParams("inst_hold_rank", { org_type: "fund" });
    } else if (activeTab === "sharelift") {
      fetchGlobalFeatureParams("share_lift", {
        view: "detail",
        period: "day",
        market: "all",
        cycle: "month",
      });
    } else if (activeTab === "holdernum") {
      fetchGlobalFeatureParams("holder_num_rank", { order: "concentrate" });
    } else if (activeTab === "ipoyield") {
      fetchGlobalFeatureParams("ipo_yield", { order: "date" });
    } else if (activeTab === "indexconst") {
      fetchGlobalFeatureParams("index_constituents", { index: 1, page_size: 2000 });
    }
  }, [activeTab, fetchGlobalFeature, fetchGlobalFeatureParams]);

  const handleStockClick = useCallback(
    (code: string) => {
      const isIndex = code.startsWith("SH000") || code.startsWith("SZ399");
      if (isIndex) {
        setSelectedStock({ code, name: code });
        setStockTrends([]);
        return;
      }
      useConfigStore.getState().updateConfig({
        ...useConfigStore.getState().config,
        ticker: code,
      });
      fetchMarketData(code, new Date().toISOString().slice(0, 10));
      navigateTo("market_data");
    },
    [fetchMarketData, navigateTo],
  );

  const bypassOverviewGate = activeTab === "stocklist" || activeTab !== "overview";

  if (loading && !data && !bypassOverviewGate) {
    return (
      <div className="flex items-center justify-center h-full gap-2 text-[#787B86] text-sm">
        <Loader2 size={16} className="animate-spin" />
        加载市场数据…
      </div>
    );
  }

  if (error && !data && !bypassOverviewGate) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3">
        <span className="text-sm text-[#F23645]">✕ {error}</span>
        <button onClick={fetchData} className="text-xs text-[#2962FF] hover:underline flex items-center gap-1">
          <RefreshCw size={12} /> 重试
        </button>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-[#0D1117]">
      {/* Secondary Tab Bar */}
      <div className="flex items-center gap-0 border-b border-[#1E222D] px-2 bg-[#131722] overflow-x-auto whitespace-nowrap scrollbar-thin scrollbar-thumb-[#2A2E39]">
        {MARKET_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2 text-[12px] transition-colors ${
              activeTab === tab.key
                ? "text-[#2962FF] border-b-2 border-[#2962FF] font-medium"
                : "text-[#787B86] hover:text-[#D1D4DC]"
            }`}
          >
            {tab.label}
          </button>
        ))}
        <span className="ml-auto text-[10px] text-[#4C525E] pr-2">{data?.timestamp ?? ""}</span>
      </div>

      {/* Tab Content */}
      {activeTab === "stocklist" && (
        <div className="flex-1 min-h-0">
          <StockListPanel onStockClick={handleStockClick} />
        </div>
      )}

      {activeTab === "overview" && data && (
        <MarketOverviewDashboard
          data={data}
          selectedStock={selectedStock}
          stockTrends={stockTrends}
          onStockClick={handleStockClick}
        />
      )}

      <MarketSecondaryTabs
        activeTab={activeTab}
        globalCache={globalCache}
        fetchGlobalFeatureParams={fetchGlobalFeatureParams}
      />
    </div>
  );
}
