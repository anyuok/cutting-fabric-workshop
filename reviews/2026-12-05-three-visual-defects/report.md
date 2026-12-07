# 对抗性评审报告 · critic-2026-12-05-three-visual-defects-r1

- 范围：新算法设计任务阶段一：三视觉缺陷只读诊断（脚本 + JSON 产物）
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 4 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| C-REACH-001 | P1 | fixed（已复核） | output/tests/artifacts/data/newtask-visual-defects/three-defects-diagnosis.json:1632 | 零裁切可达性结论 'NOT_REACHABLE_BY_PATH_GEOMETRY_ALONE_UNDER_VECTOR_MASK_SETTING1' 是自相矛盾的绝对化表述，不能作为阶段二机制决策依据。证据只证明当前导出的贴合式路径集合会裁切像素（脚本 :770-777 的 observed/mechanism），并未证明 VECTOR_MASK_SETTING1 下任何几何路径都不可达；同一产物 :1641 的候选 2 恰好是 '保留 VECTOR_MASK_SETTING1 + 让路径严格包围 alpha（含亚像素采样残差）' 的纯几何变更。12-03 BLOCKED 结案 output/codex-reply-2026-12-03-roundA44-v8.md:14-17 明确要求不得扩大为绝对不可修。应限定为 '按当前贴合式路径生成规则且不允许改变切割线的条件下不可达'，并把候选 2 标为几何可达但受 12-03 不外扩约束待裁决。 | - |
| C-TRACE-004 | P2 | fixed（已复核） | output/tests/artifacts/data/newtask-visual-defects/three-defects-diagnosis.json:337 | 首裁阶段结论（first_clip_stage=mask_paths）在产物里只有阶段函数名，没有 file:line；可达性证据却带 psd_export.py:89-90，二者证据粒度不对称，复核者无法从 JSON 直接定位首裁阶段源码。脚本虽在 :683-696 复演同一调用链，且源码 psd_import.py:417-427 可核对，但 JSON 未落任何 stage→源码行号。 | - |
| C-PROVENANCE-005 | P2 | fixed（已复核） | output/tests/artifacts/data/newtask-visual-defects/three-defects-diagnosis.json:1409 | check detail 字段 'audit_script_on_same_file' 暗示仓库内 audit_8831_5xl_export.py 已在 5XL (18).psd 上执行；但该脚本 EXPORT 常量写死为 '5XL (9).psd'。诊断实际是在自己脚本 :596-602 用等价公式重算，数字经我独立复算一致，但来源标签不可复现，属于出处的过度声明。 | - |
| C-METRIC-002 | P2 | fixed（已复核） | output/tests/artifacts/scripts/diagnose_three_visual_defects.py:134 | clip_dark_px 不是'被裁暗像素'计数：clip_metrics 传入的 white 是布尔 alpha（full_white = img[:,:,3] > 127），NumPy 中 True<80 与 False<80 均为 True，所以 clipped & (white<80) 恒等于 clipped，clip_dark_px 逐层等于 clip_px。产物把这一重复量当独立量测写入 9 层基线，容易把'所有被裁像素'误读成'黑线/暗墨被裁像素'。 | - |
| C-ASSERT-003 | P2 | fixed（已复核） | output/tests/artifacts/scripts/diagnose_three_visual_defects.py:561 | 'f5_pixel_sha256_same_all_comparable_layers' 断言只检查 diff_pixels 为空，未要求 same_pixels 达到预期可比值；即使所有 31 层 topil() 都不可用（same=0, diff=[]）该 check 仍 PASS。因此 20/20 中此项是空断言，无法守住 AC0 的像素同一性。 | - |
