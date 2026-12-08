# 前端对接开发交接说明（M2 首切片）

> 基线文档：`code/docs/api.md`（v1.0）
> 交接日期：2026-12-08
> 后端状态：`/api/v1` 主链路已实现并通过 29 个测试
> 前端状态：M2 首切片已接入（推荐 + SSE + 画像 + 历史 + 反馈），`src/data/mock.ts` 已移除

## 1. 本次目标

先完成一条真实纵向切片，不追求一次接完全部页面：

```text
输入 query
-> POST /api/v1/chat/stream
-> session / agent_status / intent / token / result / done
-> 结果卡与 Agent 轨迹使用真实数据
-> 反馈落库
```

完成后再依次接画像、历史会话、地图页和指标。

## 2. 运行方式

后端：

```powershell
cd D:\Project\AB_ReDFood\code\backend
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

前端：

```powershell
cd D:\Project\AB_ReDFood\code\frontend
npm run dev
```

`vite.config.ts` 已把 `/api` 代理到 `http://127.0.0.1:8000`。

## 3. 认证

开发阶段直接使用：

```text
X-Demo-User: frontend-dev
```

不需要先做登录页。接入认证后再切换为：

```text
Authorization: Bearer <access_token>
```

## 4. 首切片接口范围

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/v1/recommend` | 非流式推荐，先用于联调和兜底 |
| POST | `/api/v1/chat/stream` | SSE 对话主链路 |
| GET | `/api/v1/profile` | 画像 |
| PATCH | `/api/v1/profile` | 更新画像 |
| GET | `/api/v1/sessions` | 历史列表 |
| GET | `/api/v1/sessions/{id}` | 历史详情（返回原始快照） |
| POST | `/api/v1/feedback` | 反馈 |
| GET | `/api/v1/metrics/summary` | 演示指标 |

## 5. SSE 接入要求

- `/chat/stream` 是 `POST`，不能用原生 `EventSource`，必须用 `fetch` + `ReadableStream` 解析 `event:` / `data:` 帧。
- 事件顺序：`session -> agent_status* -> intent -> token* -> result -> done`。
- 同一节点会收到 `running` 和 `done` 两次 `agent_status`。
- `token` 只用于解释文本，不承载结构化结果。
- `result` 是完整 `RecommendationResult`，前端用它渲染结果卡和地图 POI。
- 当前服务端不发心跳，首个事件超时建议设为 30 秒。
- 收到 `done` 前不得把请求标记为完成；`done.status` 可能为 `completed / partial / failed`。

## 6. 类型替换要求

现有 `src/types/index.ts` 是 Mock 形状，不能直接当作 API 类型。至少需要：

- 新增 `src/api/client.ts`：统一 baseURL、JSON 序列化、`X-Demo-User`、错误解析。
- 新增 `src/api/types.ts` 或重写 `src/types/index.ts`：字段与 `api.md` 保持一致，使用 `snake_case`。
- `ResultCard.vue` 需要按 `RecipeItem` / `RestaurantItem` 重写，不能继续读取 `cover`、`meta`、`x`、`y` 等 Mock 字段。
- `TraceStep` 需要从 `trace[].agent/label/status/duration_ms` 映射，不再使用本地假进度。
- `SessionSummary` 使用 `created_at`、`result_count`、`latency_ms`，不是 `time`、`resultCount`。

当前 Mock 引用点：

```text
src/views/WorkspaceView.vue
src/views/SessionsView.vue
src/views/SessionDetailView.vue
src/views/MapView.vue
src/stores/recommendation.ts
```

## 7. 地图与探店记录边界

- 当前 `map_state.provider` 为 `mock`，坐标来自种子数据，不是真实高德结果。
- 地图页可以先用 v4 视觉骨架渲染 `restaurants[].location.lat/lng` 的 POI，但不得宣称已接真实高德。
- 探店记录当前只有 `status`、`visited_at`、`note`；`blogger_name`、`review`、`video` 只是 P1 规划，前端不得提前依赖。

## 8. 错误与降级

- 未认证返回 `401`，错误体包含 `code`、`message`、`detail`、`request_id`。
- Provider 失败时推荐接口仍返回 `200`，通过 `degraded=true` 和 `degraded_reasons` 表达。
- `map_state.reason` 可能为 `map_key_missing` 或 `provider_timeout`。
- 地图、定位或内容聚合失败时，不得丢弃食谱和餐馆结果。

## 9. 验收标准

1. 食谱 query 能渲染真实 `recipes`，页面无 Mock 数据回退。
2. `both` query 同时渲染 `recipes` 和 `restaurants`。
3. SSE 轨迹按事件顺序更新，收到 `result` 后展示结构化结果。
4. Provider 降级时仍展示结果，并出现降级提示。
5. 历史详情读取保存的快照，修改画像后旧会话内容不变。
6. 重复反馈返回幂等结果，不重复计数。
7. `npx vitest run --pool=threads` 与 `npx vue-tsc --build` 通过。

## 10. 变更纪律

如确需改字段，必须在同一次改动中同步：

```text
backend serializer / payload
+ docs/api.md
+ frontend API 类型
+ 相关测试
```

不得只改前端类型或只在聊天里口头约定。
