# 食刻 API 契约 v1.2

本文档是前端与后端联调的接口基线。后端按本文档实现，前端按本文档接入，任何字段变更都必须同步更新本文档和前端类型定义。

- Base URL: `/api/v1`
- 数据格式: JSON，SSE 事件使用 `text/event-stream`
- 命名: 所有 JSON 字段使用 `snake_case`
- 认证: JWT Bearer；演示环境允许 `X-Demo-User: demo`
- 当前阶段: 前端已接入 `/api/v1`（推荐、SSE、画像、历史、反馈、高德地图与探店详情）；后端推荐主链路已由 LangGraph `StateGraph` 编排，SSE 已改为按节点实时推送
- 前端路由: `/`、`/map`、`/profile`、`/sessions`、`/sessions/:id`

## 1. 通用约定

### 1.1 请求头

| Header | 必填 | 说明 |
|---|---|---|
| `Authorization` | 是* | `Bearer <access_token>`；`DEMO_MODE=true` 时可用 `X-Demo-User` 代替 |
| `X-Demo-User` | 否 | 演示模式游客身份；与 `Authorization` 二选一，存在 JWT 时优先使用 JWT |
| `X-Request-Id` | 否 | 客户端请求 ID，便于日志关联 |
| `Content-Type` | 是 | `application/json`，SSE 请求同样使用 JSON body |
| `Accept` | 否 | SSE 请求必须为 `text/event-stream` |

开发联调阶段推荐先带 `X-Demo-User: frontend-dev`，不必先实现登录页；接入登录后再切换为 `Authorization: Bearer <access_token>`。

### 1.2 认证与权限

- 登录成功返回 `access_token`、`refresh_token`、`expires_in`。
- 除 `auth/register`、`auth/login`、`healthz` 外，其余接口默认要求认证。
- 用户只能访问自己的画像、会话、反馈和路线记录。
- 管理接口不在本契约范围内。

### 1.3 时间、单位与坐标

| 类型 | 规则 |
|---|---|
| 时间 | ISO 8601 字符串，服务端输出 UTC，例如 `2026-12-08T10:42:00Z` |
| 金额 | 人民币元，number，最多两位小数 |
| 距离 | 整数米 |
| 时长 | 整数秒 |
| 评分 | 0 到 5，最多一位小数 |
| 匹配分 | 0 到 1，保留四位小数 |
| 坐标 | `lat`、`lng` 为 number；默认 `coord_system: "gcj02"`，与高德一致 |
| 数组 | 无数据时返回 `[]`，不要返回 `null` |

### 1.4 分页

列表接口统一接受：

```text
page=1&page_size=20
```

- `page` 从 1 开始。
- `page_size` 默认 20，最大 100。
- 响应统一包含 `items`、`page`、`page_size`、`total`、`has_next`。

### 1.5 幂等

- `POST /chat/stream` 和 `POST /recommend` 接受可选 `client_request_id`。同一用户 10 分钟内重复提交相同 ID，返回同一 `session_id`，不得重复创建会话；状态为 `failed` 的会话不参与幂等回放，可以直接重试。
- `POST /feedback` 以 `(user, item_type, item_id, action)` 唯一。重复提交返回 `idempotent_replay: true`。
- 幂等键冲突但请求体不同，返回 `409 IDEMPOTENCY_CONFLICT`。

### 1.6 统一错误格式

```json
{
  "code": "VALIDATION_ERROR",
  "message": "参数不合法",
  "detail": {
    "query": ["不能为空"]
  },
  "request_id": "req_01J8Z3K4"
}
```

错误码：

| code | HTTP | 说明 |
|---|---:|---|
| `VALIDATION_ERROR` | 400 | 参数校验失败 |
| `AUTH_REQUIRED` | 401 | 未登录或 token 失效 |
| `FORBIDDEN` | 403 | 无权访问该资源 |
| `NOT_FOUND` | 404 | 资源不存在 |
| `CONFLICT` | 409 | 状态冲突 |
| `IDEMPOTENCY_CONFLICT` | 409 | 幂等键重复但请求不同 |
| `RATE_LIMITED` | 429 | 请求频率过高 |
| `PROVIDER_TIMEOUT` | 200/503 | Provider 超时；主推荐请求应降级返回 200 |
| `MAP_KEY_MISSING` | 200 | 地图密钥缺失，禁止让主推荐请求失败 |
| `LOCATION_UNAVAILABLE` | 200 | 定位不可用，使用城市中心或画像位置 |
| `INTERNAL_ERROR` | 500 | 未捕获的服务端错误 |

外部服务失败优先降级，不要把可恢复的 Provider 故障直接变成 500。

## 2. 枚举

### 2.1 意图

```text
recipe | restaurant | both
```

### 2.2 推荐条目类型

```text
recipe | restaurant
```

### 2.3 营业状态

```text
open | closed | unknown
```

`unknown` 必须原样返回，前端显示“营业状态未知”，不得猜成 `open`。

### 2.4 Agent 状态

```text
pending | running | done | error | skipped
```

### 2.5 反馈动作

```text
click | save | unsave | reject | unreject | rate
```

### 2.6 路线方式

```text
walking | driving | transit
```

### 2.7 画像枚举

| 字段 | 可选值 |
|---|---|
| `spice_level` | `none`、`mild`、`medium`、`hot` |
| `cooking_skill` | `beginner`、`intermediate`、`advanced` |
| `budget_level` | `low`、`medium`、`high` |
| `constraint.type` | `allergy`、`condition`、`goal`、`avoidance` |
| `constraint.severity` | `hard`、`soft`、`goal` |

健康约束示例 code：`peanut_allergy`、`shellfish_allergy`、`low_fat`、`sugar_control`、`low_purine`、`low_sodium`、`no_cilantro`。

## 3. 数据对象

### 3.1 GeoPoint

```json
{
  "lat": 30.2084,
  "lng": 120.2115,
  "coord_system": "gcj02",
  "source": "browser",
  "accuracy_m": 35
}
```

`source`: `browser | manual | profile | city_center | poi`。

### 3.2 UserProfile

```json
{
  "id": "c1e0c7a8-5d24-4a9b-9f36-3f8b6f5f2a11",
  "nickname": "林",
  "city": "杭州",
  "location": {
    "lat": 30.2084,
    "lng": 120.2115,
    "coord_system": "gcj02",
    "source": "profile"
  },
  "budget_per_person": 80,
  "budget_level": "medium",
  "spice_level": "mild",
  "cuisines": ["川菜", "家常菜"],
  "cooking_skill": "intermediate",
  "household_size": 2,
  "default_radius_m": 3000,
  "health_goals": ["low_fat"],
  "created_at": "2026-12-01T08:00:00Z",
  "updated_at": "2026-12-08T10:42:00Z"
}
```

### 3.3 HealthConstraint

```json
{
  "id": "f4d7d6d1-9e1b-4f8d-8f2f-6a0d8f6c1b22",
  "code": "peanut_allergy",
  "name": "花生过敏",
  "type": "allergy",
  "severity": "hard",
  "active": true,
  "source": "user",
  "note": "包含花生油也需提示",
  "created_at": "2026-12-01T08:00:00Z",
  "updated_at": "2026-12-01T08:00:00Z"
}
```

硬约束必须由数据库规则和确定性代码执行，LLM 不得裁决过敏原或疾病忌口。

### 3.4 Evidence

```json
{
  "source": "recipe_db",
  "label": "食谱库：少油麻婆豆腐",
  "ref": "recipe:7f3b2c",
  "url": null
}
```

`source`: `recipe_db | restaurant_seed | amap_poi | user_profile | health_rule | content_provider | cache`。

### 3.5 ScoreBreakdown

食谱：

```json
{
  "semantic": 0.88,
  "profile_match": 0.93,
  "health_fit": 0.96,
  "time_fit": 1.0,
  "quality": 0.82
}
```

餐馆：

```json
{
  "semantic": 0.84,
  "profile_match": 0.91,
  "quality": 0.88,
  "proximity": 0.76,
  "context_fit": 0.9,
  "freshness": 0.8
}
```

硬约束过滤必须发生在打分之前；`score_breakdown` 用于论文分析和调试，不得省略。

### 3.6 RecipeItem

```json
{
  "id": "recipe-7f3b2c",
  "type": "recipe",
  "title": "少油麻婆豆腐",
  "summary": "用鸡胸肉末和少油做法替代传统肉末，保留川味。",
  "cuisine": "川菜",
  "difficulty": "easy",
  "cook_time_min": 30,
  "servings": 2,
  "image_url": "https://cdn.example.com/recipes/mapo-tofu.jpg",
  "tags": ["低脂", "高蛋白", "川菜"],
  "score": 0.92,
  "score_breakdown": {
    "semantic": 0.88,
    "profile_match": 0.93,
    "health_fit": 0.96,
    "time_fit": 1.0,
    "quality": 0.82
  },
  "reason": "符合你偏好的川味，烹饪时间在 30 分钟内，并已按花生过敏硬约束过滤。",
  "evidence": [
    {
      "source": "recipe_db",
      "label": "食谱库：少油麻婆豆腐",
      "ref": "recipe:7f3b2c",
      "url": null
    },
    {
      "source": "health_rule",
      "label": "花生过敏硬过滤",
      "ref": "constraint:peanut_allergy",
      "url": null
    }
  ],
  "ingredients": [
    {
      "name": "嫩豆腐",
      "amount": 300,
      "unit": "g",
      "optional": false,
      "allergens": []
    },
    {
      "name": "鸡胸肉末",
      "amount": 100,
      "unit": "g",
      "optional": false,
      "allergens": []
    }
  ],
  "steps": [
    {
      "order": 1,
      "text": "豆腐切块后焯水，沥干备用。",
      "duration_min": 3
    },
    {
      "order": 2,
      "text": "鸡胸肉末炒香，加入豆瓣酱与少量水，放豆腐小火焖 5 分钟。",
      "duration_min": 8
    }
  ],
  "nutrition": {
    "kcal": 286,
    "protein_g": 22.4,
    "fat_g": 12.6,
    "carb_g": 18.2,
    "fiber_g": 4.1,
    "sugar_g": 3.2,
    "sodium_mg": 620,
    "purine_mg": 85
  },
  "constraint_check": {
    "passed": true,
    "hard_constraints_applied": ["peanut_allergy"],
    "excluded_ingredients": []
  },
  "disclaimer": "仅作日常饮食参考，不替代医生或营养师建议。",
  "is_demo": true,
  "data_freshness": {
    "source_updated_at": "2026-11-30T00:00:00Z",
    "is_cached": false
  }
}
```

### 3.7 RestaurantItem

```json
{
  "id": "rest-9a21c4",
  "type": "restaurant",
  "title": "巷里川小馆",
  "amap_poi_id": "B0FFG2X8K1",
  "category": "川菜",
  "address": "滨江区星光大道 128 号 2 层",
  "city": "杭州",
  "phone": "0571-00000000",
  "location": {
    "lat": 30.2101,
    "lng": 120.2188,
    "coord_system": "gcj02",
    "source": "poi"
  },
  "rating": 4.7,
  "avg_cost": 76,
  "price_level": "medium",
  "business_status": "open",
  "business_hours": [
    {
      "days": "mon-sun",
      "open": "11:00",
      "close": "14:00"
    },
    {
      "days": "mon-sun",
      "open": "17:00",
      "close": "22:00"
    }
  ],
  "distance_m": 1200,
  "tags": ["川菜", "四人桌", "微辣可调"],
  "image_url": "https://cdn.example.com/restaurants/xiangli.jpg",
  "score": 0.9,
  "score_breakdown": {
    "semantic": 0.84,
    "profile_match": 0.91,
    "quality": 0.88,
    "proximity": 0.76,
    "context_fit": 0.9,
    "freshness": 0.8
  },
  "reason": "距你 1.2 km，人均 76 元接近预算，有四人桌且可调微辣，适合本次聚餐。",
  "evidence": [
    {
      "source": "amap_poi",
      "label": "高德 POI：巷里川小馆",
      "ref": "poi:B0FFG2X8K1",
      "url": null
    }
  ],
  "route_summary": {
    "walking": {
      "distance_m": 1100,
      "duration_s": 720
    },
    "driving": {
      "distance_m": 1800,
      "duration_s": 360
    },
    "transit": {
      "distance_m": 2300,
      "duration_s": 1080
    }
  },
  "content_links": [],
  "is_demo": true,
  "data_freshness": {
    "source_updated_at": "2026-12-08T09:30:00Z",
    "is_cached": false
  }
}
```

约束：

- `title`、`address`、`phone`、`business_hours`、`business_status` 必须来自 POI 或种子数据。
- LLM 只能生成 `reason` 等解释文本，不得编造餐馆事实。
- `business_status` 为 `unknown` 时，前端不得显示“营业中”。
- `route_summary` 可为空对象，但存在时必须包含对应方式的距离和时长。

### 3.8 TraceEvent

```json
{
  "agent": "health_constraint",
  "label": "健康约束",
  "status": "done",
  "detail": "花生过敏硬过滤完成，排除 3 道食谱",
  "started_at": "2026-12-08T10:42:01.120Z",
  "ended_at": "2026-12-08T10:42:01.180Z",
  "duration_ms": 60
}
```

### 3.9 RecommendationResult

```json
{
  "session_id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
  "request_id": "req_01J8Z3K4",
  "conversation_id": "conv_01J8Z3K0",
  "intent": "both",
  "confidence": 0.91,
  "decision_summary": "同时给出 2 道在家做的食谱和 3 家附近餐馆，便于比较。",
  "location_fallback": false,
  "degraded": false,
  "degraded_reasons": [],
  "partial_errors": [],
  "constraints_applied": ["peanut_allergy", "low_fat"],
  "timings": {
    "total_ms": 2100,
    "intent_ms": 120,
    "profile_ms": 80,
    "recipe_ms": 640,
    "restaurant_ms": 720,
    "geo_ms": 380,
    "ranking_ms": 90,
    "explain_ms": 70
  },
  "recipes": [],
  "restaurants": [],
  "trace": [],
  "map_state": {
    "provider": "amap",
    "available": true,
    "key_present": true,
    "reason": null
  },
  "generated_at": "2026-12-08T10:42:03Z"
}
```

约束：

- `recipes` 和 `restaurants` 是稳定的结构化字段，不要只返回拼接好的 `items` 文本。
- `degraded_reasons` 元素格式为 `{code, provider, message, cache_age_s}`。
- `partial_errors` 元素格式为 `{code, provider, message, recoverable}`。
- `partial_errors[].code` 取 Provider 错误码或 `NODE_TIMEOUT`；`NODE_TIMEOUT` 表示对应节点超出预算并已降级。
- `map_state.provider` 取 `mock` 或 `amap`；当前开发环境默认是 `mock`，前端不得把 Mock 坐标当作真实高德结果。
- `map_state.reason` 可为 `map_key_missing`、`provider_timeout` 或 `null`。
- 地图不可用时，`recipes` 和 `restaurants` 仍必须返回。

### 3.10 SessionSummary

```json
{
  "id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
  "title": "低脂川菜，两个人吃",
  "query": "今晚想在家做个 30 分钟以内的低脂川菜，两个人吃",
  "intent": "recipe",
  "result_count": 2,
  "degraded": false,
  "created_at": "2026-12-08T10:42:03Z",
  "latency_ms": 2100
}
```

## 4. 认证

### 4.1 注册

`POST /auth/register`

请求：

```json
{
  "username": "lin",
  "email": "lin@example.com",
  "password": "demo-password-123",
  "nickname": "林"
}
```

成功：`201 Created`

```json
{
  "user": {
    "id": "c1e0c7a8-5d24-4a9b-9f36-3f8b6f5f2a11",
    "username": "lin",
    "email": "lin@example.com",
    "nickname": "林"
  },
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### 4.2 登录

`POST /auth/login`

请求：

```json
{
  "username": "lin",
  "password": "demo-password-123"
}
```

成功：`200 OK`，响应结构与注册一致。

失败：`401 AUTH_REQUIRED`，不区分“用户不存在”和“密码错误”。

### 4.3 刷新 Token

`POST /auth/refresh`

请求：

```json
{
  "refresh_token": "eyJ..."
}
```

成功：

```json
{
  "access_token": "eyJ...",
  "expires_in": 3600
}
```

## 5. 画像与健康约束

### 5.1 获取画像

`GET /profile`

成功：`200 OK`，返回 `UserProfile`。

### 5.2 更新画像

`PATCH /profile`

请求为 `UserProfile` 的部分字段：

```json
{
  "nickname": "林",
  "city": "杭州",
  "budget_per_person": 80,
  "spice_level": "mild",
  "cuisines": ["川菜", "家常菜"],
  "household_size": 2,
  "default_radius_m": 3000
}
```

成功：`200 OK`，返回更新后的完整 `UserProfile`。

### 5.3 获取健康约束

`GET /profile/constraints`

```json
{
  "items": [
    {
      "id": "f4d7d6d1-9e1b-4f8d-8f2f-6a0d8f6c1b22",
      "code": "peanut_allergy",
      "name": "花生过敏",
      "type": "allergy",
      "severity": "hard",
      "active": true,
      "source": "user",
      "note": "",
      "created_at": "2026-12-01T08:00:00Z",
      "updated_at": "2026-12-01T08:00:00Z"
    }
  ]
}
```

### 5.4 新增健康约束

`POST /profile/constraints`

```json
{
  "code": "low_fat",
  "name": "低脂目标",
  "type": "goal",
  "severity": "goal",
  "active": true,
  "note": "晚餐优先低脂"
}
```

成功：`201 Created`，返回新约束。

同一个用户重复添加相同 `code` 返回 `409 CONFLICT`。

### 5.5 修改健康约束

`PATCH /profile/constraints/{id}`

```json
{
  "active": false,
  "note": "暂停两周"
}
```

成功：`200 OK`，返回完整约束。

### 5.6 删除健康约束

`DELETE /profile/constraints/{id}`

成功：`204 No Content`。

硬约束被删除或停用时，下一次推荐必须重新计算约束快照，历史会话不回算。

## 6. 推荐与对话

### 6.1 SSE 对话入口

`POST /chat/stream`

请求头：

```text
Accept: text/event-stream
Cache-Control: no-cache
```

请求：

```json
{
  "query": "今晚要么在家做，要么附近吃，帮我决定",
  "conversation_id": "conv_01J8Z3K0",
  "client_request_id": "client_01J8Z3K4",
  "location": {
    "lat": 30.2084,
    "lng": 120.2115,
    "coord_system": "gcj02",
    "source": "browser",
    "accuracy_m": 35
  },
  "client_context": {
    "timezone": "Asia/Shanghai",
    "local_time": "2026-12-08T18:42:00+08:00",
    "party_size": 2,
    "budget_per_person": 80,
    "scene": "dinner"
  },
  "options": {
    "max_recipes": 5,
    "max_restaurants": 5,
    "radius_m": 3000,
    "include_content": true,
    "force_refresh": false
  }
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `query` | 是 | 1 到 2000 字符 |
| `conversation_id` | 否 | 多轮对话 ID；不传则创建新会话 |
| `client_request_id` | 否 | 前端幂等键 |
| `location` | 否 | 缺失时使用画像位置，再缺失时使用城市中心 |
| `client_context` | 否 | 前端已知场景，后端仍需从 query 校验意图 |
| `options` | 否 | 推荐数量、半径、内容聚合开关 |

响应：`200 OK`，`text/event-stream`。事件顺序：

```text
session -> agent_status* -> intent -> token* -> result -> done
```

任一阶段可插入 `error`，但最终必须发送 `done`。客户端在收到 `done` 前不得把请求视为完成。

当前执行层使用 LangGraph：

```text
supervisor -> context -> [recipe_agent || restaurant_agent] -> join
-> restaurant_finalize -> merge -> explain -> finalize
```

- `both` 场景会并行启动 `recipe_agent` 与 `restaurant_agent`。
- 餐馆 POI 的网络检索留在并行分支；SQLite 落库、排序和内容聚合在 `restaurant_finalize` 串行完成，避免共享缓存数据库锁。
- 餐馆 Provider 最多尝试 2 次；最终失败时回退本地种子数据并返回 `degraded=true`。
- `trace` 始终按 `supervisor -> intent -> profile -> health_constraint -> location -> recipe/restaurant -> ranking -> explanation` 的稳定顺序返回，前端不需要处理并行完成顺序。
- `/chat/stream` 由图执行事件驱动：节点开始时立即推送 `agent_status(running)`，节点结束时补该节点的真实 trace（`status=done`）；未调度的分支推送 `status=skipped`。
- 同一 `client_request_id` 的重复请求仍走幂等回放，回放会在极短时间内重放已保存的 trace，不重新执行图。
- 节点预算由 `RECOMMENDATION_NODE_BUDGETS` 控制：`recipe_agent` 超时返回空食谱并写 `partial_errors`，`restaurant_agent` 超时回退种子餐馆并置 `degraded=true`，内容聚合超时保留餐馆结果并写 `partial_errors`。超时节点的 `trace.status` 为 `error`。

#### 6.1.1 session

```text
event: session
data: {"session_id":"3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f","request_id":"req_01J8Z3K4","conversation_id":"conv_01J8Z3K0"}
```

#### 6.1.2 agent_status

```text
event: agent_status
data: {"agent":"intent","label":"意图路由","status":"running","detail":"正在判断食谱、餐馆或双场景","duration_ms":null}
```

节点建议：

```text
supervisor
intent
profile
health_constraint
location
recipe_retrieval
restaurant_retrieval
content
ranking
explanation
```

同一节点的 `running` 和 `done` 使用相同 `agent` 值。`running` 在图节点开始时推送，
`done` 携带该节点的真实 `duration_ms`；当前意图下未调度的分支推送 `skipped`。
双分支场景中，食谱与餐馆的 `running` 可以同时出现，`done` 按实际完成顺序到达，
最终 `result.trace` 仍按稳定顺序给出完整轨迹。

#### 6.1.3 intent

```text
event: intent
data: {"intent":"both","confidence":0.91,"decision_summary":"拆成食谱与餐馆两条分支"}
```

#### 6.1.4 token

```text
event: token
data: {"text":"我先按时间和健康约束过滤食谱，"}
```

`token` 只用于解释文本流式展示，不得承载结构化结果。

#### 6.1.5 result

```text
event: result
data: {"session_id":"3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f","request_id":"req_01J8Z3K4","intent":"both","decision_summary":"双场景各给一组结果","location_fallback":false,"degraded":false,"degraded_reasons":[],"partial_errors":[],"timings":{"total_ms":2100},"recipes":[],"restaurants":[],"trace":[],"map_state":{"provider":"amap","available":true,"key_present":true,"reason":null}}
```

`result` 必须是完整 `RecommendationResult`。实际传输时建议压缩为单行 JSON。

#### 6.1.6 error

```text
event: error
data: {"code":"AMAP_TIMEOUT","message":"高德服务超时，已使用缓存","detail":{"provider":"amap"},"recoverable":true,"request_id":"req_01J8Z3K4"}
```

可恢复错误不应终止结果返回。不可恢复错误之后仍需发送 `done`，且 `done.status` 为 `failed`。

#### 6.1.7 done

```text
event: done
data: {"session_id":"3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f","request_id":"req_01J8Z3K4","status":"completed","timings":{"total_ms":2100}}
```

`status`: `completed | partial | failed`。`degraded=true` 或 `partial_errors` 非空时返回
`partial`；图内未预期异常返回 `failed`。

#### 6.1.8 心跳

当前版本由节点事件驱动，`session` 在请求预检完成后立即返回，之后随节点执行持续推送
`agent_status`。尚未发送 `: keep-alive` 注释心跳；单次地图 Provider 调用受
`RECOMMENDATION_NODE_BUDGETS.restaurant_agent`（默认 8 秒，两次重试均分）与 `AMAP_TIMEOUT`
（默认 4 秒）中更小者约束，因此事件间隔有明确上界。前端首个事件等待超时仍建议 30 秒。

### 6.2 非流式推荐

`POST /recommend`

请求：

```json
{
  "query": "附近人均 80 左右，适合四个人聚餐，不要太辣",
  "conversation_id": null,
  "client_request_id": "eval_0001",
  "location": null,
  "client_context": {
    "timezone": "Asia/Shanghai",
    "party_size": 4
  },
  "options": {
    "max_recipes": 0,
    "max_restaurants": 5,
    "radius_m": 3000
  }
}
```

成功：`200 OK`，返回完整 `RecommendationResult`。

该接口用于调试、离线评估和前端兜底，不发送 SSE。Provider 失败或节点超时时仍返回 200：
地图失败通过 `degraded` 标记，其余分支超时写入 `partial_errors`。

## 7. 会话历史

### 7.1 会话列表

`GET /sessions?page=1&page_size=20&intent=both&degraded=false&from=2026-12-01T00:00:00Z&to=2026-12-31T23:59:59Z&q=聚餐`

参数均可选。

响应：

```json
{
  "items": [
    {
      "id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
      "title": "四人聚餐，附近不要太辣",
      "query": "附近人均 80 左右，适合四个人聚餐，不要太辣",
      "intent": "restaurant",
      "result_count": 5,
      "degraded": true,
      "created_at": "2026-12-07T11:10:00Z",
      "latency_ms": 2480
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 1,
  "has_next": false
}
```

### 7.2 会话详情

`GET /sessions/{id}`

返回原始推荐快照，不得按当前模型或当前画像重新生成：

```json
{
  "session": {
    "id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
    "title": "四人聚餐，附近不要太辣",
    "query": "附近人均 80 左右，适合四个人聚餐，不要太辣",
    "intent": "restaurant",
    "result_count": 5,
    "degraded": true,
    "created_at": "2026-12-07T11:10:00Z",
    "latency_ms": 2480
  },
  "messages": [
    {
      "id": "msg_01",
      "role": "user",
      "content": "附近人均 80 左右，适合四个人聚餐，不要太辣",
      "created_at": "2026-12-07T11:10:00Z"
    },
    {
      "id": "msg_02",
      "role": "assistant",
      "content": "我按预算、距离和营业状态筛了附近餐馆。",
      "created_at": "2026-12-07T11:10:02Z"
    }
  ],
  "result": {},
  "feedback": [
    {
      "id": "int_01",
      "item_type": "restaurant",
      "item_id": "rest-9a21c4",
      "action": "save",
      "rating": null,
      "created_at": "2026-12-07T11:12:00Z"
    }
  ],
  "snapshot_version": "v1"
}
```

`result` 为当时保存的完整 `RecommendationResult`。历史详情中的 `degraded`、`map_state` 和 `trace` 必须保留。

## 8. 反馈

`POST /feedback`

```json
{
  "idempotency_key": "fb_01J8Z4A0",
  "session_id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
  "item_type": "restaurant",
  "item_id": "rest-9a21c4",
  "action": "save",
  "rating": null,
  "reason": "适合四人聚餐",
  "context": {
    "rank": 1,
    "scene": "dinner"
  }
}
```

`rate` 动作必须提供 1 到 5 的整数 `rating`；其他动作 `rating` 为 `null` 或省略。

成功：`200 OK`

```json
{
  "interaction_id": "int_01",
  "accepted": true,
  "idempotent_replay": false,
  "created_at": "2026-12-08T10:43:00Z"
}
```

规则：

- `save` 与 `unsave` 互斥，`reject` 与 `unreject` 互斥。
- 同一动作重复提交只保留一条记录。
- 反馈写入失败不得影响已返回的推荐结果。
- “想去/已去”等餐馆状态只影响餐馆域，不影响食谱推荐。

## 9. 食谱与餐馆详情

### 9.1 食谱详情

`GET /recipes/{id}`

```json
{
  "item": {}
}
```

`item` 为完整 `RecipeItem`，应包含食材、步骤、营养和来源。

### 9.2 餐馆详情

`GET /restaurants/{id}`

```json
{
  "item": {},
  "content_links": [],
  "visit_records": [
    {
      "id": "visit_21",
      "restaurant_id": "rest-9a21c4",
      "status": "visited",
      "blogger_name": "小满探店",
      "visited_at": "2026-11-22T00:00:00Z",
      "rating": 4,
      "review": "环境安静，靠窗位置适合聊天，人均比菜单预估略高。",
      "video": {
        "platform": "bilibili",
        "title": "巷里川小馆 探店｜小满探店",
        "url": "https://search.bilibili.com/all?keyword=%E5%B7%B7%E9%87%8C%E5%B7%9D%E5%B0%8F%E9%A6%86%20%E6%8E%A2%E5%BA%97",
        "cover_url": null,
        "published_at": "2026-11-22T12:00:00Z",
        "duration_s": 642
      }
    }
  ],
  "user_status": "want_to_go"
}
```

`item` 为完整 `RestaurantItem`。`visit_records` 按探店时间倒序返回，没有记录时为 `[]`。
`user_status` 取 `none | want_to_go | visited | favorite`，是当前演示用户对该餐馆的状态。

探店记录当前由种子数据生成，用于演示博主、评价和视频元数据。`video.url` 指向 B 站搜索页或原视频页，
前端只做外链跳转，不做站内播放、下载或转码。

### 9.3 内容链接

`GET /content/links?item_type=restaurant&item_id=rest-9a21c4`

```json
{
  "items": [
    {
      "platform": "bilibili",
      "title": "杭州滨江四人聚餐探店",
      "summary": "人均 80 左右的川菜小馆体验。",
      "cover_url": "https://cdn.example.com/content/cover.jpg",
      "url": "https://www.bilibili.com/video/BV000000",
      "fetched_at": "2026-12-01T00:00:00Z"
    }
  ]
}
```

只保存标题、摘要、封面和原视频链接。前端跳转到原平台观看，不做站内播放、下载或转码。

## 10. 位置与路线

### 10.1 POI 搜索

`GET /geo/poi?lat=30.2084&lng=120.2115&radius_m=3000&keyword=川菜&category=food&open_now=true&page=1&page_size=20`

响应：

```json
{
  "items": [
    {
      "poi_id": "B0FFG2X8K1",
      "name": "巷里川小馆",
      "category": "川菜",
      "address": "滨江区星光大道 128 号 2 层",
      "city": "杭州",
      "location": {
        "lat": 30.2101,
        "lng": 120.2188,
        "coord_system": "gcj02",
        "source": "poi"
      },
      "rating": 4.7,
      "avg_cost": 76,
      "business_status": "open",
      "business_hours": [
        {
          "days": "mon-sun",
          "open": "11:00",
          "close": "22:00"
        }
      ],
      "distance_m": 1200,
      "source": "amap",
      "updated_at": "2026-12-08T09:30:00Z"
    }
  ],
  "source": "amap",
  "degraded": false,
  "cached_at": null,
  "location_fallback": false,
  "page": 1,
  "page_size": 20,
  "total": 1,
  "has_next": false
}
```

定位失败时：

```json
{
  "items": [],
  "source": "cache",
  "degraded": true,
  "cached_at": "2026-12-08T08:00:00Z",
  "location_fallback": true,
  "page": 1,
  "page_size": 20,
  "total": 0,
  "has_next": false
}
```

`source` 取 `mock`、`amap`、`seed` 或 `cache`，表示本次 POI 数据实际来自哪里。

`location_fallback: true` 时前端显示“未获取到定位，已使用城市中心”，并保留列表结果。

当 `PROVIDER_MODE=live` 且 `MAP_PROVIDER=amap` 时，后端使用高德 Web 服务 Key 查询真实周边 POI；
查询成功后会同步写入本地 `Restaurant` 表。高德超时或额度错误时返回本地种子餐馆，并设置
`source=seed`、`degraded=true`，推荐主链路不会因此返回 500。

前端高德 JS API 使用独立的 `VITE_AMAP_JS_KEY`；如控制台启用了安全密钥，同时配置
`VITE_AMAP_JS_SECURITY_CODE`。前端不得读取或保存高德 Web 服务 Key。

### 10.2 路线规划

`POST /geo/route`

```json
{
  "session_id": "3e1a6f2c-1a4e-4e71-bf8a-6f1b2c3d4e5f",
  "origin": {
    "lat": 30.2084,
    "lng": 120.2115,
    "coord_system": "gcj02",
    "source": "browser"
  },
  "destination": {
    "poi_id": "B0FFG2X8K1",
    "location": {
      "lat": 30.2101,
      "lng": 120.2188,
      "coord_system": "gcj02",
      "source": "poi"
    }
  },
  "mode": "walking"
}
```

成功：

```json
{
  "route_id": "route_01J8Z5",
  "mode": "walking",
  "origin": {
    "lat": 30.2084,
    "lng": 120.2115,
    "coord_system": "gcj02",
    "source": "browser"
  },
  "destination": {
    "lat": 30.2101,
    "lng": 120.2188,
    "coord_system": "gcj02",
    "source": "poi"
  },
  "distance_m": 1100,
  "duration_s": 720,
  "polyline": "120.2115,30.2084;120.2188,30.2101",
  "steps": [
    {
      "instruction": "沿星光大道向东步行 600 米",
      "distance_m": 600,
      "duration_s": 420
    }
  ],
  "source": "amap",
  "degraded": false,
  "cached_at": null
}
```

Provider 超时但存在缓存时返回 `200`，`degraded: true`。没有任何可用数据时返回 `200`：

```json
{
  "route_id": null,
  "mode": "walking",
  "distance_m": null,
  "duration_s": null,
  "polyline": null,
  "steps": [],
  "source": "none",
  "degraded": true,
  "cached_at": null,
  "error": {
    "code": "PROVIDER_TIMEOUT",
    "message": "路线服务暂不可用，请稍后重试"
  }
}
```

前端据此显示“路线暂不可用”，但不得清空餐馆列表。

## 11. 健康检查与指标

### 11.1 健康检查

`GET /healthz`

无需认证。

```json
{
  "status": "ok",
  "version": "0.1.0",
  "time": "2026-12-08T10:42:00Z",
  "database": "ok",
  "providers": {
    "llm": {
      "mode": "mock",
      "healthy": true
    },
    "embedding": {
      "mode": "mock",
      "healthy": true
    },
    "map": {
      "mode": "mock",
      "healthy": true
    },
    "content": {
      "mode": "mock",
      "healthy": true
    }
  }
}
```

### 11.2 演示指标

`GET /metrics/summary`

```json
{
  "sessions_total": 128,
  "recommendations_total": 256,
  "avg_latency_ms": 2140,
  "degraded_rate": 0.06,
  "feedback_total": 94,
  "save_rate": 0.31
}
```

该接口用于演示和论文图表，不替代生产监控。

## 12. P1 扩展（已实现）

以下接口不阻塞首版联调，但字段命名必须与本文档一致。

### 12.1 餐馆访问记录

`GET /restaurants/{id}/visit-records`

```json
{
  "items": [
    {
      "id": "visit_21",
      "restaurant_id": "rest-9a21c4",
      "status": "visited",
      "blogger_name": "小满探店",
      "visited_at": "2026-11-22T00:00:00Z",
      "rating": 4,
      "review": "环境安静，靠窗位置适合聊天，人均比菜单预估略高。",
      "video": {
        "platform": "bilibili",
        "title": "巷里川小馆 探店｜小满探店",
        "url": "https://search.bilibili.com/all?keyword=%E5%B7%B7%E9%87%8C%E5%B7%9D%E5%B0%8F%E9%A6%86%20%E6%8E%A2%E5%BA%97",
        "cover_url": null,
        "published_at": "2026-11-22T12:00:00Z",
        "duration_s": 642
      }
    }
  ]
}
```

`video` 只保存 `platform`、`title`、`url`、`cover_url`、`published_at`、`duration_s`，
不保存视频文件。当前种子数据使用 B 站搜索页链接，正式接入内容 Provider 后再替换为可验证的原视频地址。

### 12.2 更新餐馆状态

`PUT /restaurants/{id}/status`

```json
{
  "status": "want_to_go"
}
```

`status`: `want_to_go | visited | favorite | none`。

成功返回：

```json
{
  "restaurant_id": "rest-9a21c4",
  "status": "want_to_go",
  "updated_at": "2026-12-08T10:44:00Z"
}
```

该状态只影响餐馆域，不得改变食谱推荐。

## 13. 前端状态映射

| 状态 | 触发条件 | 前端表现 |
|---|---|---|
| `loading` | 请求进行中且无旧结果 | 推荐区显示理解需求中的加载态 |
| `empty` | 请求成功但两组结果均为空 | 显示空状态和建议放宽条件 |
| `error` | 不可恢复错误 | 显示错误文案与重试按钮 |
| `degraded` | `result.degraded=true` | 显示降级提示，保留结果 |
| `location_denied` | `location_fallback=true` | 显示使用城市中心提示，保留列表 |
| `map_key_missing` | `map_state.reason=map_key_missing` | 显示地图占位，列表和路线入口仍可用 |

前端不得因为地图、定位或内容聚合失败而丢弃推荐结果。

## 14. 后端验收清单

- `GET /api/v1/healthz` 返回 200，包含 Provider 模式。
- `/chat/stream` 按 `session -> agent_status* -> intent -> token* -> result -> done` 顺序输出。
- `agent_status` 由 LangGraph 节点事件驱动，在图执行结束前即可收到 `running` 与 `done`。
- `result` 同时包含 `recipes`、`restaurants`、`degraded`、`timings` 和 `trace`。
- 硬健康约束在打分前过滤，响应列出 `constraints_applied`。
- 高德超时返回 `degraded=true` 和缓存结果，不返回 500。
- 地址、店名、营业状态来自 POI 或种子数据。
- 历史详情返回原始快照，不重新生成。
- 反馈重复提交幂等。
- 地图密钥缺失时，推荐列表仍完整返回。
- 所有列表接口分页，所有错误响应包含 `code`、`message`、`detail`、`request_id`。
- 测试覆盖食谱、餐馆、双场景三个纵向切片，以及 Provider 失败降级。

## 15. 变更记录

| 版本 | 日期 | 说明 |
|---|---|---|
| v1.2 | 2026-12-10 | `/chat/stream` 改为节点级实时 SSE，支持 running/done/skipped 与失败会话落库 |
| v1.1 | 2026-12-10 | 推荐主链路接入 LangGraph，支持双场景并行分支、Provider 重试与降级 |
| v1.0 | 2026-12-08 | 前端联调基线，覆盖认证、画像、SSE、推荐、历史、反馈、POI、路线和降级状态 |
