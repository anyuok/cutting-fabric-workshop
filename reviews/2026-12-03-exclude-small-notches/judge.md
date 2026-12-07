# 独立裁决

## 结论：BLOCK

- **F-01（P1）证据充分，阻断提交。** 当前主回归用例在 `src/plugin-service/tests/test_pattern_notches.py:103` 调用 `mask_paths(mask,1.)`，未启用新增的 `bridge_part_notches=True` 分支；反例也走默认分支。因而现有测试不能证明本次新增的 `_protected_notch_boxes`、`forced_folds` 及 `read_regions` 生产接线生效。现有评审材料中也没有可替代的生产分支测试输出。
- **F-02（P1）证据充分，阻断提交。** `docs/07-计划/插件实现任务板-v0.1.md:59` 的 Q14 仍为 `open`，而 diff 已在 `psd_import.py:359-362,410,417,437` 按裁片名称启用生产行为，并在 `curve_fit.py:253-264,657-669,708-709` 对原受保护几何采用强制折角处理。该实现所依赖的业务区分规则尚未关闭，且启用生产开关后的正反例证据缺失。

两条 P1 均为 `open`，无 `fixed`、`false_positive` 或带人工书面确认的 `accepted_risk` 证据；按仓库对抗性评审门禁，不得提交或标记任务完成。
