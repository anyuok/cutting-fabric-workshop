# 桌面登录记忆验证 · 2026-12-16

- `node --test src/plugin-web/tests/login.test.cjs desktop/electron/scripts/auth-login.test.cjs` 通过 17/17。
- Windows 本地 Electron 加载真实 main、preload 和登录页，使用独立 userData、回环静态服务和模拟认证。依次运行 `desktop/electron/node_modules/electron/dist/electron.exe output/tests/plugin-web/remember.cjs` 和附加 `--resume-test` 的第二进程，均退出 0。脚本按测试目录规则仅本地保留。
- 第一进程验证加密文件不含样例密码、列表无密码、服务隔离、同账号跨租户不匹配拒绝、失败或过期不新增、非登录页不能读取列表。恢复 B 后选择 A，确认点击后仅提交 A 一次。先改密码再改账号取消勾选，删除当前项和取消勾选后登录均清除对应记录。最后手动勾选并登录 A。
- 第二进程复用测试目录，验证打开时选中 A、密码未进入页面、请求数为零。点击登录后模拟服务收到 A 对应的测试密码。
- `git diff --check` 对本次涉及的已有文件通过。`node scripts/check-project.mjs` 报告既有 better-notes 技能副本缺失，未修改技能目录。
- 未覆盖 macOS、真实 ERP 及安装包升级。
