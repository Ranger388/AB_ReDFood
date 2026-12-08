# 食刻 ReDFood

基于多 Agent 的位置感知美食推荐系统。当前版本已经把后端纵向链路跑通：
认证、画像与健康约束、食谱/餐馆推荐、SSE 进度、历史快照、反馈、POI、
路线和内容链接。前端工作台目前仍使用 `frontend/src/data/mock.ts`，尚未切换到真实 API。

接口契约见 [`docs/api.md`](docs/api.md)。

## License

MIT License. See [`LICENSE`](LICENSE).

## 目录

```text
code/
├─ backend/                 Django 5.2 + DRF
│  ├─ config/               settings、根路由
│  └─ mainapp/              模型、视图、Provider、业务服务、测试
├─ frontend/                Vue 3 + Vite + Pinia（当前为 Mock 数据）
├─ docs/api.md              前后端接口契约 v1.0
└─ scripts/                 PowerShell 开发脚本
```

## 环境要求

- Python 3.12 或 3.13
- Node.js 24.12+（当前前端依赖要求）
- 默认使用 SQLite，不需要 Docker、Redis 或 PostgreSQL

## 后端启动

```powershell
cd D:\Project\AB_ReDFood\code\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

也可以直接运行：

```powershell
powershell -ExecutionPolicy Bypass -File D:\Project\AB_ReDFood\code\scripts\backend-setup.ps1
powershell -ExecutionPolicy Bypass -File D:\Project\AB_ReDFood\code\scripts\backend-dev.ps1
```

演示认证：

```text
X-Demo-User: demo
```

## 后端验证

```powershell
cd D:\Project\AB_ReDFood\code\backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m ruff check mainapp config
.\.venv\Scripts\python.exe manage.py test
```

当前测试覆盖 29 个用例，包括 SSE 事件顺序、花生过敏硬过滤、地图/内容/
Embedding 降级、幂等窗口、历史快照、反馈域隔离和 POI/路线接口。

## 前端启动与验证

```powershell
cd D:\Project\AB_ReDFood\code\frontend
npm ci
npm run dev
```

```powershell
npx vitest run --pool=threads
npx vue-tsc --build
npx vite build
```

如果 `vitest` 默认 forks 池在当前 Windows 环境报 `spawn EPERM`，使用上面的
`--pool=threads`。

## 手工接口检查

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/healthz

$headers = @{ "X-Demo-User" = "demo" }
$body = @{
  query = "附近人均 80 左右，适合四个人聚餐，不要太辣"
  options = @{ max_recipes = 0; max_restaurants = 3 }
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/api/v1/recommend `
  -Method Post `
  -Headers $headers `
  -ContentType "application/json" `
  -Body $body
```

SSE：

```powershell
curl.exe -N `
  -H "X-Demo-User: demo" `
  -H "Accept: text/event-stream" `
  -H "Content-Type: application/json" `
  --data '{"query":"今晚要么在家做，要么附近吃，帮我决定","options":{"max_recipes":2,"max_restaurants":2}}' `
  http://127.0.0.1:8000/api/v1/chat/stream
```

事件顺序应为：

```text
session -> agent_status* -> intent -> token* -> result -> done
```

## 当前限制

- LLM、Embedding、Map、Content 目前均为 Mock Provider；真实高德和真实模型适配器尚未接入。
- 检索使用关键词加 Mock 向量分，不是 pgvector 语义检索。
- SSE 目前按确定性流水线输出 Agent 轨迹，尚未引入 LangGraph 并行执行。
- 地图、路线和内容链接使用本地 Mock 数据；内容链接跳转 B 站，不做站内播放或下载。
- SQLite 适合当前单机演示，未接入 Redis、Channels 或 PostgreSQL。
- 前端尚未接入真实 API，联调前仍需把 `mock.ts` 替换为接口请求和 SSE 客户端。
