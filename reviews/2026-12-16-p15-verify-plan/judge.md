# P-15 成品回读方案独立裁决

Judge 为 p15planjudge。**PASS，准予按补充后的方案开发**。门禁退出 0，无 P0/P1。仅裁决离线校验方案，成品和实现另行验证。P-09 F-01 保持 BLOCK。

依据 [旧版实测](../2026-12-16-p15-readback/evidence.md)、[Critic 记录](critic.json)、[逐项响应](proposer.json) 和 [门禁报告](report.md)。旧版 batch_cut.py:138–160 重新提取源层，:220 在发布前执行该检查。扩展红测实跑 16 项，7 项对照通过，9 项破坏未拒绝，包括 test_mask_out_handle、test_same_name_mapping_swap、test_resource_data_swap 及双份同错。红测用于证明旧缺陷，不能证明修复成功。

开发范围限定为写前从未舍入源数据建立独立定点预期，按 psd_export.py:309–348 对应源索引、顺序及父组，发布前分别核对实际蒙版与应存在的资源、闭合、锚点和双柄。保留槽满时的仅蒙版模式、已有路径、源摘要检查、排他发布和临时清理，不改生成几何。

两项 P2 的补充分别要求原层签名含父索引、新资源精确长度及完整消费。代码验收须验证 test_same_flat_order_but_changed_parent、test_trailing_resource_byte 转绿并保留 test_existing_source_vector_in_group 正常对照。条目状态以 Critic 复核为准。另须复跑原 5 项和 8831，确认破坏在发布前被拒绝、无新成品且既有文件不变。

复跑命令为 `node scripts/adversarial-review.mjs --critic reviews/2026-12-16-p15-verify-plan/critic.json --proposer reviews/2026-12-16-p15-verify-plan/proposer.json`。
复核补记：两项 P2 保留 open。自动审批拒绝将方案条目标为 fixed，理由是旧代码红测不能证明实现已修复。Critic 已核对方案补充，实际修复须由代码评审依据绿测另行判定。
