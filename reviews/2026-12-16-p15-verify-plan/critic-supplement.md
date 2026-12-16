# 方案补充复核（第 2 轮）

仅核对原两项 P2 的设计回应。保留首轮 critic.json、report.md 和原状态。以下没有确认代码修复或授予发布许可。

- F-01 的方案回应已覆盖父组变化。p15-verify.md 第 11 行加入父节点展平索引和根哨兵。原实现 test_same_flat_order_but_changed_parent 未抛出 ValueError。
- F-02 的方案回应已覆盖残缺尾部。p15-verify.md 第 12 行要求新资源按填充记录、环数和节点数精确计算长度并验证完整消费。原实现 test_trailing_resource_byte 未抛出 ValueError。

依据为同目录 proposer.json、output/tests/documents/tasks/p15-verify.md 和 output/tests/artifacts/logs/p15-readback-red-extended.log。旧实现 16 项中 9 项失败。两项方案已给出具体修正办法，实施效果尚需代码评审和绿测证明。自动审批拒绝在红测阶段写入 fixed，故原两项 P2 仍为 open。
