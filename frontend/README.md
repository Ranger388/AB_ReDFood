# 食刻前端

Vue 3 + TypeScript + Pinia + Vue Router 实现的 v4 自然有机工作台。

## 页面

```text
/                 对话与推荐工作台
/map              附近地图与路线
/profile          画像与健康约束
/sessions         历史会话
/sessions/:id     历史推荐快照
```

当前使用 `src/data/mock.ts` 中的本地数据，接口契约见 `../docs/api.md`。
后端接入后，将 SSE 的 `result` 映射到 Pinia 推荐状态即可。

## 命令

```sh
npm install
npm run dev
npm run build
node node_modules/vitest/vitest.mjs run
```

开发服务器默认地址为 `http://127.0.0.1:5173/`，`/api` 代理到
`http://127.0.0.1:8000`。
