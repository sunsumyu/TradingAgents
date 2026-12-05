# API 认证与暴露面加固方案（提案）

> 日期：2026-11-28 ｜ 状态：**提案（待评审，本轮不动代码）**｜ 2026-12-06 补正：补充开发入口的绑定面（§1、§2、§4），修正 WebSocket 的校验对象（§3）
> 起因：项目完备度审查（2026-11-28）发现后端零认证 + CORS 全开；用户裁决「先出设计提案」。
> 共享词汇/事实基线：根目录 `CONTEXT.md`；变更安全守则见 `docs/specs/2026-09-27-eastmoney-aligned-platform-plan.md` §0.1。

---

## 0. 决策摘要（待评审）

| # | 决策 | 取值 |
|---|------|------|
| D1 | 本轮范围 | 仅方案评审，不改代码 |
| D2 | 推荐组合 | **方案 A（Origin 白名单）为必做 + 方案 B（共享 token）为可选加固**；方案 C（用户体系）不做 |
| D3 | 顺带项 | 统一异常 handler + 错误响应 schema（与认证同批实施，独立可回滚） |
| D4 | 兼容性 | 本机单用户场景零配置开箱即用；新增配置项均有默认值 |

---

## 1. 现状事实（已验证，2026-11-28）

| 事实 | 位置 |
|---|---|
| CORS `allow_origins=["*"]` 且 `allow_credentials=True`（该组合本身不合 CORS 规范，浏览器对带凭证请求会拒绝通配源） | `tradingagents_api/server.py` 的 CORSMiddleware 配置 |
| 全 API 包无任何鉴权（无 `Depends`/`Security`/JWT；唯一自定义 Header 是 `Idempotency-Key`） | `tradingagents_api/routers/analysis.py` 等 |
| 生产路径（`start_gui.py` → `_start_backend.py`）默认绑定 `127.0.0.1:8800`（可用 `TRADINGAGENTS_BACKEND_HOST` 覆盖） | `tradingagents/config.py` 的 `BACKEND_HOST`/`BACKEND_PORT` |
| 开发入口 `python -m tradingagents_api.server` 固定绑定 `0.0.0.0:8000`（uvicorn reload）——与生产路径不同，局域网可达，且同样没有鉴权 | `tradingagents_api/server.py` 的 `main()` |
| WebSocket 端点 `/ws/realtime` 同样无 Origin 校验（握手请求带 Origin 头） | `tradingagents_api/routers/realtime.py` |
| 无全局异常 handler；错误处理为 85 处端点级 `HTTPException`，模式一致但无统一响应 schema | `tradingagents_api/routers/*.py` |

## 2. 威胁面分析

**T1 绑定面**：生产路径默认 loopback，直接网络攻击需要本机权限 → 现状可接受。风险在两种情况下成立：用户显式设 `TRADINGAGENTS_BACKEND_HOST=0.0.0.0`；或使用开发入口 `python -m tradingagents_api.server`（固定绑定 `0.0.0.0:8000`）。

**T2 浏览器侧跨站调用（loopback 也挡不住，核心威胁）**：CORS `allow_origins=["*"]` 意味着用户浏览器里**任意网页**的 JS 都可以向 `http://127.0.0.1:8800` 发起跨源请求并**读取响应**。恶意/被注入页面可静默调用 `/api/portfolio`（模拟盘交易）、`/api/watchlist`、`/api/alerts`、`/api/analyze`（消耗 LLM 费用）、`/api/cache/clear` 等。绑定 127.0.0.1 不防此场景——请求来自本机浏览器自身。

**T3 本机其它进程**：同用户任意进程本就可访问同权限资源，认证提升有限（可接受）。

## 3. 方案对比

| 方案 | 内容 | 防 T2 | 防 T1 | 代价 | 评价 |
|---|---|---|---|---|---|
| **A. Origin 白名单** | 中间件校验 `Origin` 头（HTTP 请求与 WebSocket 握手都带）：白名单 = Tauri 壳（`tauri://localhost`、`http://tauri.localhost`——实际取值需实施时抓包确认）+ dev（`http://localhost:5173`）+ 不带 Origin 的本机工具调用（curl 等）；其余 403。同时把 CORS `allow_origins` 从 `*` 收紧到同一白名单，并处理 `allow_credentials` 组合 | ✅ | ✅ | 一个中间件 + 若干单测，改动集中在 `server.py`、`routers/realtime.py` | **必做**。专治浏览器侧；零配置 |
| **B. 共享 token** | 启动时生成/读取 `~/.tradingagents/api_token`；Tauri 壳经 fs 插件读取并注入请求头 `X-API-Token`；后端依赖校验（WS 用 query/header）。浏览器页面读不到本地文件 → 拿不到 token；`/api/config` 等端点不得回显 token | ✅ | ✅ | 前后端各 ~30 行 + 1 个启动器改动 | 可选加固。与 A 叠加（深度防御） |
| C. 用户体系（JWT/密码） | 登录流程、会话管理 | ✅ | ✅ | 大 | **不做**——单用户桌面应用过度设计 |

## 4. 推荐实施（评审通过后）

1. **必做**：方案 A + CORS 收紧 + WS Origin 校验（同一中间件链）。
2. **可选**：方案 B，作为 `platform` 加固独立工单（涉及 `start_gui.py` token 传递与前端 `backendUrl.ts` 注入，改动面更大）。
3. **同批顺带（D3）**：`app.add_exception_handler(Exception, ...)` 兜底 handler + 统一错误响应 `{error: {code, message, detail?}}`；既有 85 处 `HTTPException` 语义不变（分步迁移，先兜底后收敛）。
4. 配置项：`TRADINGAGENTS_API_ORIGINS`（逗号分隔，默认白名单）、`TRADINGAGENTS_API_TOKEN`（方案 B，默认自动生成）。
5. **待评审确认**：开发入口 `python -m tradingagents_api.server` 是否改为默认绑定 `127.0.0.1`（现为 `0.0.0.0:8000`）。如有局域网调试需求，可改用环境变量显式开启。

## 5. 验收标准（实施时）

- [ ] 非 Origin 白名单页面的跨源 fetch/WS 被 403（浏览器实测：恶意页脚本读不到响应）
- [ ] Tauri 壳、`npm run dev`、curl（无 Origin）三者全部不受影响（回归：前端全量 + 后端全量绿）
- [ ] `allow_credentials=True` 与通配源的不合规范组合消除
- [ ] 未捕获异常返回统一错误 schema 而非裸 500 堆栈；日志含 request id
- [ ] 新增配置项写入 `docs/DEVELOPMENT.md` §6 配置参考与 `tradingagents/default_config.py`
- [ ] 开发入口默认不再绑定 `0.0.0.0`（或经确认保留，并在文档里写明风险）

---

*本提案基于 2026-11-28 代码库事实编写，2026-12-06 补正一次；评审通过后经 `/to-tickets` 拆工单实施。*
