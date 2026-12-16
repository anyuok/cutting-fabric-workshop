# 账号历史验证 · 2026-12-16

使用 Windows 隔离测试目录、回环服务和模拟账号。无真实 ERP 请求。测试脚本按项目规则保留在本地。

- `node --test src/plugin-web/tests/login.test.cjs desktop/electron/scripts/auth-login.test.cjs` 通过 17/17。
- `desktop/electron/node_modules/electron/dist/electron.exe output/tests/plugin-web/remember.cjs` 及追加 `--resume-test` 的第二进程均退出 0。使用真实桌面桥和系统加密。取消后原账号保留，解密测试记录确认省略密码，不能再由主进程代填。恢复该账号时密码必填，切换到另一个租户的同名账号后可以一键登录。首次不保存密码再开启不会重复添加。
- `desktop/electron/node_modules/electron/dist/electron.exe output/tests/plugin-web/browser-login.cjs` 退出 0。无桌面桥的 Chromium 环境中检查 IndexedDB 测试记录，确认仅目标账号移除密码。验证了切换、重新打开、首次只保存账号、重新勾选、明确取消后输入途中匹配已有账号仍不勾选，以及多窗口删除。
- 未覆盖真实 ERP、macOS 或其他浏览器引擎。旧版本已经删除的历史账号无法从本地恢复。
