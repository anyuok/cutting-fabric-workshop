# 对抗性评审报告 · 2026-12-05-no-model-deploy

- 范围：no-model-deploy 修复复核（F1/F2/F3 三项，round1 结论 NEEDS-FIX）；不重开已 close 维度，除非修复本身引入新问题
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 2 · P3 2

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F1 | P1 | fixed（已复核） | src/plugin-web/app/workbench.js:11 | 训练/样本库入口经程序化 click 绕过 hidden（round1 finding） | - |
| F2 | P2 | fixed（已复核） | src/plugin-service/tests/test_foreground.py:28 | degraded 分支无自动化测试（round1 finding） | - |
| F3 | P2 | fixed（已复核） | src/plugin-web/app/joint_selection.js:21 | 联合识别开关可手动开启并点出 400 英文 ONNX 错误（round1 finding） | - |
| F4 | P3 | rejected（已复核） | src/plugin-service/app/smart.py:7 | 条件导入不覆盖「包存在但损坏」（DLL 损坏仍启动期 ImportError） | - |
| F5 | P3 | rejected（已复核） | src/plugin-service/tests/test_pattern_notches.py:89 | 「HEAD 既有失败」声明需基线复跑固化 | - |
