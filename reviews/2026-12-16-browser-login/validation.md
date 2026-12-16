# 桌面及浏览器默认记住密码验证

2026-12-16，Windows 本地隔离测试目录，所有账号和认证响应均为模拟数据。根据追加需求，初始默认勾选，切换账号保留用户手动选择，身份变化清除旧密码引用。

- `node --test src/plugin-web/tests/login.test.cjs desktop/electron/scripts/auth-login.test.cjs` 通过 17/17。
- `desktop/electron/node_modules/electron/dist/electron.exe output/tests/plugin-web/remember.cjs` 和追加 `--resume-test` 第二次运行均退出 0。覆盖桌面默认勾选、退出进程再打开、点击才登录、删除、取消保存、同名租户隔离、错误及过期响应。
- `desktop/electron/node_modules/electron/dist/electron.exe output/tests/plugin-web/browser-login.cjs` 退出 0。无 preload 和桌面桥的 Chromium 窗口通过回环 HTTP 加载真实登录页。新窗口回填，IndexedDB 中密钥不可导出且记录为密文，账号切换按租户区分。错误密码未覆盖旧记录，认证服务变化时未发送请求，取消和删除后重新打开均符合预期。
- 三个回归场景均通过。延迟认证配置响应时不可提前提交，手动取消后选择已记住的账号保持未勾选，两个窗口恢复同一记录后一个登录、另一个删除，再打开列表为空。

测试脚本按仓库规则仅本地保留。未连接真实 ERP，未构建安装包，未测试其他浏览器引擎。
