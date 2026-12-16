# 浏览器和桌面登录独立裁决

2026-12-16 · Judge browserjudge · **PASS**

对照 [二轮复核](critic.json)、[逐项回应](proposer.json)、[门禁报告](report.md) 和登录页差异，三项均已修复，无未关闭的 P0/P1，无风险豁免。

| 条目 | 裁决依据 |
| --- | --- |
| F-01 · P1 | `login.js` 的 `update` 按租户和账号复用记录 ID，并检查原记录和密码。双窗口回归中，一页登录后另一页删除，重开列表为空。 |
| F-02 · P2 | `login.html` 初始勾选，`selectEntry` 保留当前选择。手动取消后再选账号仍未勾选。 |
| F-03 · P2 | `canSubmit` 检查初始化状态。延迟配置响应期间提交被禁用，恢复后可提交。五秒超时降级和忽略迟到列表由代码核对。 |

核对了本地 `output/tests/artifacts/web-login-result.txt` 和 `remember-result.txt` 的通过记录。[验证记录](validation.md) 另载认证测试 17/17 通过。裁决限于所列模拟认证及 Windows 桌面、无 preload 的 Chromium 场景，未覆盖真实 ERP、安装包或其他浏览器引擎。
