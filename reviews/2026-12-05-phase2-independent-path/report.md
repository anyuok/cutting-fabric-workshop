# 对抗性评审报告 · 2026-12-05-phase2-independent-path-critic

- 范围：阶段二候选1：psd_export.py 以文档级路径资源替代 VECTOR_MASK_SETTING1；test_psd_source_export.py 断言改写。只读评审，未读提议者自评报告。
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 3 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| C-P1-001 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:134 | 候选1把裁片路径从图层 VECTOR_MASK_SETTING1 改为文档级路径资源，直接破坏已验收的 DH1036/AI 导出主流程：ai_cutline_export.py:31 的 has_vector_mask() 读回必失败，export_dh1036 在任何输出写出前抛异常，/api/ai-cutline/export 无法返回结果。未改 ai_cutline_export.py 不是越界保留，而是共享 annotate_psd 契约的范围遗漏。 | - |
| C-P2-003 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:102 | psd-tools 1.27.0 的 Resource 枚举只定义 2000-2009 与 2990-2997；_set_path_resource 用首个空槽而不是可用枚举槽，当源 PSD 已有 10 条文档路径（2000-2009 全占用）时取到 2010，Resource(2010) 抛 ValueError，整个导出失败。 | - |
| C-P2-004 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:105 | 路径资源统一命名 Cut NNN，未写出裁片名/源图层索引的映射；多裁片合并场景只留空组名，下游无法可靠判定哪条路径属于哪片，只能按 bbox 猜测，ACG 证据因此存在错配风险。 | - |
| C-P2-002 | P2 | fixed（已复核） | src/plugin-service/tests/test_psd_source_export.py:38 | 测试从 assertTrue(has_vector_mask) 反转为 assertFalse(any(has_vector_mask))，把导致 DH1036 失败的新行为写成期望，却没有新增任何覆盖 _verify_export/export_dh1036 的回归；4 tests OK 只证明改后行为自洽，不能证明主流程未破坏。 | - |
