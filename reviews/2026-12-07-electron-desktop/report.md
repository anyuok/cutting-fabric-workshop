# 对抗性评审报告 · 2026-12-07-electron-desktop

- 范围：ADR-0002 / desktop/electron 第三条本机交付线 —— 第 2 轮仅复核 round1 未关闭项
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 0 · P2 6 · P3 1

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-03 | P2 | fixed（已复核） | desktop/electron/lib/backend.js:46 | 探活把 HTTP 4xx 视为已就绪，可能误绑非工坊进程。 | - |
| F-04 | P2 | fixed（已复核） | desktop/electron/lib/backend.js:91 | Windows taskkill 即发即弃，stop 后端口仍瞬时存活。 | - |
| F-06 | P2 | accepted_risk | desktop/electron/lib/paths.js:42 | 打包产物未捆绑 Python/后端 exe，纯净 Windows 双击会 boot 失败，与产品表述有落差（Q42 open）。 | - |
| F-01 | P2 | fixed（已复核） | desktop/electron/main.js:57 | will-navigate 对任意 file:// URL 一律放行，未限制为启动页 loading.html。 | - |
| F-02 | P2 | fixed（已复核） | desktop/electron/main.js:8 | 未使用 app.requestSingleInstanceLock，多实例可重复 spawn Flask。 | - |
| F-05 | P2 | fixed（已复核） | desktop/electron/scripts/smoke-psd.mjs:16 | PSD 烟测默认样本路径写死构建机绝对路径，clone 后不可复现。 | - |
| F-07 | P3 | fixed（已复核） | desktop/electron/package.json:57 | plugin-web extraResources 未排除 tests/ 与 *.browser.cjs，目录包膨胀。 | - |
