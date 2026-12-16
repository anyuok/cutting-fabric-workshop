# P-15 成品校验回归

基线为 feat/psd-batch-prototype-v2 的 2953acf 和工作树已有导入、拟合改动。正式变更仅在 [batch_cut.py](../../src/plugin-service/app/batch_cut.py)，最终 SHA-256 为 c8f09841aa4980982281d89cd49f0bd49f3f6861ae2aa37713f3577b6156cb58。没有重写生成几何。原 5 项测试从原工作树恢复到本工作树，仅调整临时目录。新增 23 项。遵循仓库约定，两份测试在被 Git 忽略的 output/tests/plugin-service 下，本次未提交。

## 复跑

在当前仓库根执行 PowerShell。若新工作树没有本地测试文件，须检查实际发现数量，不能以退出码代替。

```powershell
py -3 -B -X utf8 -m unittest discover -s output/tests/plugin-service -p 'test_batch_cut*.py' -v
$env:PYTHONPATH = (Resolve-Path src/plugin-service).Path
py -3 -B -X utf8 -m unittest discover -s src/plugin-service/tests -p test_psd_source_export.py
py -3 -B -X utf8 -m unittest discover -s src/plugin-service/tests -p test_psd_import.py
git diff --check -- src/plugin-service/app/batch_cut.py
```

实跑分别 28/28、24/24、2/2，均退出 0。差异检查通过，仅有 Git 工作树换行提示。最终业务 diff 已用 git apply --check --reverse 核对。旧测试文件摘要 69d4fa5fbb91464dd31648af466d59bdbe559671eddc7e4e2cf6272db1473bdd，新增文件摘要 d88d2dab0476056ee183ff05d31b519d9029fa02dc2c44292a76d0d503046058。

## 验证结果

|真实 process_one 场景|修复前|最终版本|
|---|---|---|
|test_mask_out_handle 只改蒙版出柄|成功产生错误文件|发布前拒绝|
|test_same_name_mapping_swap 同名载体互换源层号|成功产生错误文件|发布前拒绝|
|test_resource_data_swap 互换资源几何|成功产生错误文件|发布前拒绝|
|test_both_name_writers_swap_source_index 两处名称同时错配|首版校验误放行|发布前拒绝|

先运行新增 19 项，原代码有 12 个错误输入误放行。第一版改正这些漏检，随后独立代码评审引出 4 个身份反例，第一版全部未拦截。返工后 28 项全部通过。四组独立故障在 verifying 阶段拒绝，目录文件名和 SHA-256 映射不变。已有目标和源文件不变，无临时残留。两份同时错一个定点单位、开环、同序移组、资源尾部多一字节、损坏原路径、缺少应有资源均拒绝。正常缩放、同名重导、原组内蒙版、路径槽部分占用及全部用尽、共享源层通过。

通过原始 8831 款式 1 5XL 运行默认无预览入口。源 c93dfdb9060a028bf428c9ebb18cdac2a3ce7a52296557d99520d3c5cafed765 未变。3735×4095 工作图输出为 6299×6906，成品 e6794604b8737b00f08715c07d31adf5db5ebcb65794bafac828f750be853176 与历史对照逐字节相同。独立读取 31 个源层、10 个闭环、435 锚、870 柄。蒙版和资源逐值一致，源索引为 1–8、12、13。未调用受阻尖臂处理。

## 边界

校验使用未舍入的生成输入预测 8.24 定点坐标。无法解析源索引的载体（如名字中含换行）会被拒绝，原件保留。额外读取原稿和临时成品，未作容量或耗时承诺。只处理本地成品一致性，未对整个批量系统或裁片视觉质量作通过判断。P-09 的 F-01 保持 BLOCK。
