# 桌面登录记忆独立裁决

2026-12-16 · Judge · PASS

[门禁报告](report.md)通过。唯一 P1 [F-01](critic.json) 已由独立 Critic 第二轮复核关闭，无未关闭的 P0/P1，无风险豁免。

核对变更后确认，登录页在租户或账号输入时一律取消勾选并清除保存记录引用。即使先编辑密码清除了 savedId，切换身份也不会继承原来的保存选择。[提议者回应](proposer.json)与复核证据一致。

裁决时复跑 node --test src/plugin-web/tests/login.test.cjs desktop/electron/scripts/auth-login.test.cjs，通过 17/17。Windows Electron 双进程模拟结果取自本目录验证记录，覆盖先改密码再改账号、重启恢复且不自动提交、服务和租户隔离。未验证 macOS、真实 ERP 或安装包升级。项目整体检查的 better-notes 缺失另计，本结论仅限桌面登录记忆。
