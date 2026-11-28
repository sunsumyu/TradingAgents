# TradingAgents 基线状态、访谈决策与工单快照（2026-09-27）

> 核心领域术语表见 [`../CONTEXT.md`](../CONTEXT.md)；2026-09-27 ~ 2026-10-02 各 Phase 交付流水见 [`DELIVERY_LOG.md`](DELIVERY_LOG.md)。

## 2. 参考产品与数据源（已验证）

### 2.1 数据源现实
- 生产数据主要来自 **东方财富**（`datacenter-web.eastmoney.com/api/data/v1/get` 的 `reportName` 报表、`push2/push2his` 行情），辅以腾讯/新浪/同花顺/akshare/mootdx/baostock。
- 反爬：`eastmoney.py` 有节流 + UA + 重试；`eastmoney_client.py` 分策略绕 TLS 指纹；`.env` 有代理绕过。
- 已知故障模式：东财 `code:9701 服务器繁忙`（可重试）、`code:9501 报表配置不存在`（reportName 错）。

### 2.2 东方财富的能力面（用于对标，来源：实地抓取）
分 12 组：行情引擎、资金流、持仓/股东、公司行动、事件（龙虎榜/大宗/两融/调研）、基本面（业绩/三表）、预期（评级/一致预期）、IPO/转债/期货/期权、选股器、资讯公告日历、组合/自选/预警（登录态）、AI（妙想/Choice）。
- 开放无鉴权可抓：`datacenter-web` 约 40 张报表、`datacenter.eastmoney.com/securities`（F10）、`push2*` 行情、`np-anotice-stock`/`reportapi`/`np-listapi`、`fund.eastmoney.com`、`emappdata`。
- 登录态：自选/组合/预警/股吧。
- 付费 🔒：Choice QuantAPI、Level-2。

### 2.3 通达信参考面
现有 `docs/specs/2026-08-29-tdx-style-platform-design.md` 等按 TDX 终端功能对标。

---

## 3. 当前实现状态（已验证，2026-09-27）

### 3.1 后端 feature 面
`FEATURE_TABLE` 共 **53** 个 key（`tradingagents_api/astock_features.py:1480-1547`）：
- **12** 个走结构化 `_parse_*`：`chip_distribution` `dragon_tiger` `northbound_flow` `concept_blocks` `profit_forecast` `lockup_expiry` `industry_comparison` `hot_stocks` `insider_transactions` `balance_sheet` `cashflow` `income_statement`。
- **41** 个走 `_passthrough_parser`（仅 raw markdown）。

端点：`POST /api/astock-features`（body: `feature/ticker/date/params`）；`GET /api/stock-info/{ticker}`。

### 3.2 明确为 stub / 假数据的功能
| feature | 问题 | 位置 |
|---|---|---|
| `neeq_abnormal_trade` | 静态文本「无公开 API」 | `tdx_reference.py:24-70` |
| `us_ipo` | 静态文本「无公开 API」 | `tdx_reference.py:159-208` |
| `hk_ipo` | 调 akshare 但**返回的是 A 股 IPO 数据**（错标） | `tdx_reference.py:104-113` |
| `st_changes` | 静态文本「ReportName 未确认」 | `survey_reference.py:248-276` |
| `company_name_changes` | 非数据功能，硬编码 demo | `survey_reference.py:165-243` |
| `survey_interaction` | ✅ 真实（`RPT_ORG_SURVEYNEW`） | `survey_reference.py:24-160` |

### 3.3 前端不可达 / 回退
- `AstockFeatureTabs` 只注册 **12** 个 Tab；但 `FeatureRenderer` 已实现 `block_trade_*`/`dividend_bonus`/`earnings_forecast|express`/`analyst_rating`/`institutional_hold` 的渲染分支 → **这 5 个 Phase 9 面板无注册 key，经个股 Tab 不可达**（`AstockFeatureTabs.tsx:206-221` vs `types.ts:651-664`）。
- `MarketOverviewPage` 21 个 Tab 中 **20 个**走 `MarkdownRenderer(raw_md)` 兜底。
- Phase 9 五个面板（BlockTrade/DividendBonus/EarningsForecast/AnalystRating/InstitutionalHold）**仅 rawMd 渲染**，无结构化字段。
- 存在两套 markdown 渲染：自研 `MarkdownRenderer`（23 处）与 `react-markdown`（报告页）。
- **孤儿组件**：`ReportCharts.tsx` 及其引用的 `charts/KlineChart|MacdChart|RsiChart|BollingerChart|SignalDashboard|FundFlowChart`；`astock/MarkdownTable.tsx`；`tradingview/DrawingManager.ts`；`shared/index.ts` + `shared/DataTable.tsx`。

### 3.4 RightInfoPanel（GAP_ANALYSIS P0）
- 现状：自行 5s 轮询 `POST /api/realtime-prices` + 一次性 `GET /api/stock-info/{ticker}`，**已绕过** prop-undefined 根因；`docs/GAP_ANALYSIS.md` 的「6 项数据不显示」未回标为已修复。
- 残留：`TradingViewLayout.tsx:334-335` 仍有调试 `console.log`。

### 3.5 文档与工单
- 方案文档：`docs/specs/`（Phase 5–9，其中 7/8/9 仍标「提案」）。
- 工单：本地文件制 `.scratch/<feature>/issues/*.md`（如 `report-visualization`、`tradingview-phase34`）。
- 无 `CONTEXT.md` / `AGENTS.md`（本文件为新建立）。
- 远端：`origin`=TauricResearch（上游）、`fork`=sunsumyu、`astock`=simonlin1212。提交信息引用 `#6`–`#14`，追踪器归属待确认。

---

## 4. 已确认决策（2026-09-27 访谈第一轮，采用默认）

| # | 决策 | 取值 |
|---|------|------|
| D1 | 交付物 | 方案文档 `docs/specs/2026-09-27-eastmoney-aligned-platform-plan.md`；评审后 `/to-tickets` |
| D2 | 参考系 | 东方财富为主（数据中心广度）；通达信降为交互层参考 |
| D3 | 范围 | 聚焦 6 引擎做深：资金流/持仓股东/公司行动/事件/基本面+预期/资讯公告日历；行情、AI 不重建 |
| D4 | 节奏 | 先 Phase 10「接通与清理」，后 Phase 12 按引擎竖切 |
| D5 | 旧文档 | 新方案引用并裁决，旧文档加指向行、不删 |
| D6 | 数据源 | `eastmoney.py` 直连为主，akshare 仅 fallback |
| D7 | 变更安全 | **不删数据/文件；不确定不擅自改；删除/覆盖先确认**（硬约束） |

## 6. 工单（Phase 10–11）

已发布至 `.scratch/eastmoney-align/issues/`，共 12 张（blockers-first 编号）：

| # | 标题 | Blocked by |
|---|------|-----------|
| 01 | 前后端 feature key 对等性测试 | — |
| 02 | 统一 feature payload 契约 | — |
| 03 | markdown 渲染器统一 | — |
| 04 | 旧文档口径回标 | — |
| 05 | 通用表渲染组件 `GenericDataTable` | 02 |
| 06 | 5 个 Phase 9 feature 结构化 parser | 02 |
| 07 | 注册 5 个 Phase 9 面板 | 06 |
| 08 | `hk_ipo` 数据错标修复 | —（待裁决） |
| 09 | stub feature 收敛 | —（待裁决） |
| 10 | 孤儿组件复活/归档 | 05 |
| 11 | 缓存 TTL 分级 | 02（待裁决） |
| 12 | 存储分工文档化（PG vs TDengine） | — |

Phase 12（EM 引擎补齐）待 Q9 定序后再拆。

## 7. 未决（待用户裁决）
1. ~~`company_name_changes`/`st_changes` 接真源~~ → **已完成（批次 8）**：深交所名称变更真源 + ST 派生。剩余 `us_ipo`/`neeq`：已实测东财 datacenter 无对应 reportName，接真源需引入港交所/阿斯达克等新站抓取，维持「暂不提供」警示 → 工单 09 余项
2. 孤儿 `ReportCharts` 系列：复活进报告页，或移入 `_archive/`？（不删除）→ 工单 10
3. Phase 12 六个引擎的优先级顺序？→ 待拆
4. `hk_ipo` 修复方向（真源 vs 显式警示）？→ 工单 08
5. 缓存 TTL 是否分级实施？→ 工单 11
