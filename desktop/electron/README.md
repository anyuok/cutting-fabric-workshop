# 裁片工坊 · Electron 本机桌面壳

第三条本机交付线（ADR-0002）。正式包**内置无模型后端**，目标机**不需要安装 Python**。窗口只加载 `http://127.0.0.1:<port>/`。

## 给使用者（别人的电脑）

1. 拿到 `JOMALL 裁片工坊` 目录包（`win-unpacked`）
2. 双击 `JOMALL 裁片工坊.exe`
3. 无需安装 Python / 无需配置环境变量

## 给构建者（本机打包）

前置：Node ≥ 18；本机 Python 3 + `src/plugin-service/requirements.txt` + `requirements-build.txt`。

完整更新教程（为什么改了源码 `npm start` 仍是旧页面、怎么同步、怎么打安装包）：见 [开发更新与打包.md](./开发更新与打包.md)。

从零部署演练（仿真实服务器：打包 → 本地更新站 → 安装 → 再发版）：见 [本地部署演练.md](./本地部署演练.md)。

```powershell
cd desktop/electron
npm install
npm run build:backend   # PyInstaller 无模型后端 -> backend-dist/
npm run smoke:backend   # 验证走内置后端
npm run pack:dir        # Windows 目录包（解压即用）
npm run pack:win        # Windows 安装包 .exe（须在 Windows 上打）
npm run pack:mac        # macOS 安装包 .dmg/.zip（须在 macOS 上打）
```

云端一次打 Win+Mac：GitHub Actions **Pack desktop installers**（`.github/workflows/pack-desktop.yml`），操作见 [开发更新与打包.md](./开发更新与打包.md) §6.4。

- Windows 产物：`release/JOMALL裁片工坊安装包.exe`（目录包在 `release/win-unpacked`，占用时可落到 `release-q42/`）
- Mac 产物：`release/JOMALL裁片工坊安装包-<arch>.dmg` 与同名 `.zip`
- 窗口/任务栏/安装包图标：`resources/icon.png` → Windows 用 `resources/icon.ico`（`scripts/gen-win-icon.ps1`；`afterPack` 写入 exe）
- `pack:nsis` 仍可用，等同 `pack:win`

开发态 `npm start`：若已有 `backend-dist` 则用内置 exe，否则回退 `py -3 launch.py`。内置 exe 读的是 `backend-dist/.../plugin-web/app`，不是直接读 `src/plugin-web/app`。

## 安全默认

- `contextIsolation: true`，`nodeIntegration: false`
- 服务绑定 `127.0.0.1`（不传 `--lan`）
- 单实例锁；导航限制本机地址

## 不做

- 不改平台 `manifest.yaml`
- 不替代含模型的 PyInstaller / 平台上架线
- 不打入模型权重
