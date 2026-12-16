# 对抗性评审报告 · 2026-12-16-p15-verify-code

- 范围：P-15 离线成品校验，首轮 batch_cut.py SHA256 FAD860869AA01978FBCC357C816F3E61A22B533FC4B0630D88A2F89E5BCC2B89
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 0 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | src/plugin-service/app/batch_cut.py:203 | 预期与写端共享两个名称生成器，仅比较完整字符串，未验证实际可解码的源索引和资源序号。同名映射错配可被发布。 | batch_cut.py 写前保存独立源索引、按后缀长度截断后的原名、资源序号及原名对应的 slug，不调用写端 _carrier_name 或 _path_resource_name。回读同时验证完整字符串和两种名称的解析字段。test_both_name_writers_swap_source_index、test_resource_writer_wrong_ordinal、test_resource_writer_wrong_source_index、test_unparseable_carrier_newline 均已先复现误放行，修复后全部在 verifying 拒绝，源和已有目标不变且无新增文件。原有长名、共享源与仅蒙版保持通过。py -3 -B -X utf8 -m unittest discover -s output/tests/plugin-service -p 'test_batch_cut*.py' -v 实跑 28/28，源码 C8F09841AA4980982281D89CD49F0BD49F3F6861AE2AA37713F3577B6156CB58。 |
