# 对抗性评审报告 · review-2026-12-05-pathA-cd-critic

- 范围：任务 C（diagnose_span_noise_floor.py + span-noise-floor.json）与任务 D（diagnose_p2_caliber.py + p2-caliber-preregistration.json）的只读对抗评审；仅采信产物、契约与本人实跑命令，未采信两份提议者自评报告
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 0 · P2 3 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| CD-P2-02 | P2 | open（已复核） | output/tests/artifacts/scripts/diagnose_p2_caliber.py:170 | D 的 prereg_precedes_detector_output 断言是字符串自证：只要 JSON 里有一句包含“门控检测器”的自述就 PASS，并不能证明预注册真的先于任何 P2 门控检测器输出。 | - |
| CD-P2-03 | P2 | open（已复核） | output/tests/artifacts/scripts/diagnose_p2_caliber.py:133 | rho_step_raw 与 geom.mean_abs_turn_deg_per_px 的公式在源码层一致，但产物未保存顶点序列，D 脚本只能信任现成字段，不能从 span-attribution.json 独立复算该统计量，削弱预注册口径的可测试性。 | - |
| CD-P2-01 | P2 | open（已复核） | output/tests/artifacts/scripts/diagnose_span_noise_floor.py:62 | 任务 C 对 span-attribution.json 的哈希断言只校验当前文件自洽，未记录或阻断其与任务 B 报告记载哈希的失配，因此 C 的溯源链把被 WROTE 副作用覆盖后的输入当成原始任务 B 输入。 | - |
