# Electron 本机桌面交付-v0.1

> 状态：待验证（实现已落盘，独立 Critic 两轮 APPROVED）。决策见 `docs/02-设计/decisions/ADR-0002-Electron本机桌面包.md`。字段与接口仍以现有本地工坊实现为准，不改平台契约。

## 1. 目标

- 提供 Windows 桌面入口：安装/解压后双击启动。
- **全部服务仅本机**：前端窗口与 `/api/*` 只访问 `127.0.0.1`，不走平台网关，不启用 `--lan`。
- 首版无模型：不打入 `models/`、`training_runtime/`；模型入口行为对齐 P-12。

## 2. 不做

- 不改 `manifest.yaml`、`contracts/`、`contracts/platform/`。
- 不替换现有 PyInstaller / 平台上架两条线。
- 不把业务逻辑重写为 Node。
- 不对外分发含权重的包。

## 3. 运行拓扑

```mermaid
flowchart LR
  ElectronMain[ElectronMain]
  FlaskLocal[Flask_127_0_0_1]
  WebStatic[plugin_web_static]
  Window[BrowserWindow]
  ElectronMain -->|spawn_no_browser| FlaskLocal
  FlaskLocal --> WebStatic
  ElectronMain -->|loadURL| Window
  Window -->|http_127_0_0_1| FlaskLocal
```

## 4. 代码位置

| 部分 | 路径 |
|---|---|
| Electron 壳 | `desktop/electron/` |
| 本地后端 | `src/plugin-service/launch.py` |
| 静态页 | `src/plugin-web/app` |
| 打包说明 | `docs/03-工程/打包与发布-v0.1.md` §6 |

## 5. 启停约定

1. 主进程选择空闲端口（默认尝试 `8765`，占用则递增）。
2. **正式包**：`spawn` 内置 `GarmentWorkbenchBackend.exe --no-browser --port <port>`（目标机无 Python）。
3. **开发回退**：无内置 exe 时才 `py -3 launch.py --no-browser --port <port>`。
4. 探活：轮询 `GET http://127.0.0.1:<port>/api/health`（`ok`+`local`），成功后 `loadURL`。
5. 窗口关闭 / `before-quit`：结束后端进程树，避免残留占用端口。
6. 禁止默认打开系统浏览器；禁止绑定 `0.0.0.0`。

## 6. 无模型资源清单（打包）

**纳入**

- `desktop/electron` 运行时与配置
- 无模型后端 onedir（由 `tools/build_backend_no_model.py` 生成，内含页面静态资源）

**排除**

- `models/`、`training_runtime/`、`local_data/`、`reference/`、`.venv/`、`build/`、`delivery/`
- 用户图片与样本；正式包不再附带 `plugin-service` 源码树

## 7. 验收口径（本任务）

- 启动后窗口打开本机首页。
- 无模型环境下 PSD 一键裁片链路不因缺模型崩溃（依赖 P-12 已落地降级）。
- 退出后本机服务进程结束、端口释放。
- `npm run validate:manifest` 仍通过；未改契约。
