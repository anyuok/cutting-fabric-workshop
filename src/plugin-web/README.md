# plugin-web

旧裁片工坊的前端。`app/` 里是页面、样式和脚本，浏览器仍通过 `/app/*` 加载。

## 边界

- 不单独起服务。页面由 `../plugin-service/server.py` 提供。
- 接口调用保持原来的同源 `/api/*`。
- 纯脚本测试在 `tests/`，用 `node --test` 运行不依赖浏览器的用例。
- 这里还不是 `manifest.yaml` 里的平台 `web` 服务，没有改宿主路由和样式隔离。
