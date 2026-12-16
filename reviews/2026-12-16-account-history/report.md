# 对抗性评审报告 · 2026-12-16-account-history

- 范围：contracts/desktop-remember-login.md、desktop/electron/lib/saved-logins.js、src/plugin-web/app/login.js 中的成功登录账号历史、密码选择和默认勾选
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 0 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | src/plugin-web/app/login.js:761 | 逐字输入新账号经过已保存密码的账号前缀时，原逻辑会覆盖用户的明确取消。 | 手动改身份时显式取消优先，包括输入中间匹配已存账号的情况。列表加载完成后核对已手填的身份。 |
