# 对抗性评审报告 · review-2026-12-05-rho-noise-critic

- 范围：任务 J：rho_step_raw 的 C1/C2 控制噪声底实测（只读评审，未改任何既有文件）
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 2 · P3 1

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| CR-RHO-001 | P1 | fixed（已复核） | output/tests/artifacts/data/newtask-b3/rho-noise-floor.json:110 | S2 产物提前使用封存的 worsened_in_task_b 形成 W+/W− 分组统计，破坏任务 I 的盲态解封时序契约。 | - |
| CR-RHO-002 | P2 | fixed（已复核） | output/tests/artifacts/data/newtask-b3/rho-noise-floor.json:26 | c2_ordered_caliber_degraded 的两个 span 仍计入 noise_floor 汇总，未按口径来源的排除规则剔除或双轨披露。 | - |
| CR-RHO-003 | P2 | fixed（已复核） | output/tests/artifacts/data/newtask-b3/rho-noise-floor.json:8570 | 新增的 control_unavailable 由 J 自造的端点投影切片规则造成，标注字面如实但『不可用』判定与任务 C 的 span 归属口径不一致。 | - |
| CR-RHO-004 | P3 | fixed（已复核） | output/tests/artifacts/data/newtask-b3/rho-noise-floor.json:20 | 机器可读产物的结论边界只列 S3/S4/S5/S6，未显式声明 S3b 与 S7 未执行，S3–S7 未齐备的表述不完整。 | - |
