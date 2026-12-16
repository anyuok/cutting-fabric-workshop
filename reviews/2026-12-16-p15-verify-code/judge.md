# P-15 离线成品回读独立裁决

**PASS**。Judge 为 p15codejudge。仅覆盖 `batch_cut.py` 最终 SHA256 `c8f09841aa4980982281d89cd49f0bd49f3f6861ae2aa37713f3577b6156cb58` 和本工作树两份批切测试。[门禁报告](report.md)范围行列出首轮哈希，最终版本以 [Critic 二轮原项复核](critic.json)、[逐条回应](proposer.json) 和独立重验哈希为准。无未关闭 P0/P1。P-09 F-01 保持 BLOCK，本裁决不涉及几何变更或发布。

- 本案 P1 F-01 已由 Critic 复核为 fixed。源码 203–212 写前记录独立索引、名称和序号，249–250、270 同时核对完整名称与解析结果。两写端一起换索引、资源序号错误、资源索引错误、换行导致载体不可解码四项从首版误放行转为拒绝。
- [方案两项 P2](../2026-12-16-p15-verify-plan/judge.md) 已有实现证据。138–152、244–246 比较父层索引，268–272 校验精确记录长度后验证路径。test_same_flat_order_but_changed_parent 和 test_trailing_resource_byte 旧版均失败，最终通过，test_existing_source_vector_in_group 正常通过。保留方案原记录。
- 单侧出柄变化、同名载体互换、资源数据互换旧版均误放行，最终真实 process_one 均在 verifying 拒绝。独立重验逐文件比对无新增、覆盖或临时残留。原 5 项和新 23 项共 28/28 通过，含缩放、同名、已有路径、仅蒙版和双份同错。两份测试摘要与独立重验一致。
- 8831 款式 1 原稿校验前后摘要一致。独立重验实际成品 6299×6906，31 源层、10 对蒙版和资源、10 闭环、435 锚点及 870 控制柄。核对成品 SHA256 为 `e6794604b8737b00f08715c07d31adf5db5ebcb65794bafac828f750be853176`，与既有基线相同。写前按工作图两轴分别归一化并截断至 8.24 定点，逐值比较，无附加容差。

本地复核依据为 `output/tests/documents/reports/p15-final-independent.md` 最终版及 `output/tests/artifacts/logs/p15-readback-{red-final,review-red,review-green}.log`。测试位于忽略目录，以下发现命令针对当前工作树。门禁实跑退出 0。

```powershell
py -3 -B -X utf8 -m unittest discover -s output/tests/plugin-service -p 'test_batch_cut*.py' -v
node scripts/adversarial-review.mjs --critic reviews/2026-12-16-p15-verify-code/critic.json --proposer reviews/2026-12-16-p15-verify-code/proposer.json
```
