# 款式 3 双轮廓复验

## 提交前隔离复测

从 d6d95c6 导出服务源码，仅应用暂存的索引和双轮廓修复。针对性测试 22/22 通过。两份原稿经 process_one 和成品校验各得到 26 个载体，每个载体仅一条闭合路径。2XL 共 1121 锚，3XL 共 1112 锚。与下文包含历史尖臂实验的本地工作树输出相比，2XL 第 1、10、22、24 片及 3XL 第 8、12、19、20、23、26 片的路径记录有差异。受阻实验未纳入提交，下文主版字节一致的比较仅针对同一工作树修复前后。

## 工作树验证

下载的 2XL (8).psd 和 3XL (2).psd 与上次 HTTP 输出哈希相同。原稿没有矢量蒙版或路径资源。实心版与组内白色线框版同框，前者产生 26 片，后者有 10 个岛达到面积门槛，分别产生外环和内环。3XL 的 L26 第 10 片同一蒙版含 52、41 锚两个环，没有关联资源。上轮修复索引后程序能完成处理，但计数和序列化校验未排除这类副本。偏移在缩放、写出之前已经存在。

[导入逻辑](../../src/plugin-service/app/psd_import.py#L765) 在主版完整生成后核对层级、整版各岛外缘、透明度、孔壁厚度、方向和单线折返。证据不足保留。源图层仍在，未统一删除内孔。参见[主体](../2026-12-17-double-plan/judge.md)、[墨色](../2026-12-17-double-ink/judge.md)、[完整折返](../2026-12-17-double-retrace/judge.md)和[代码裁决](judge.md)。

|尺寸|截图对应修后图层|锚点|同倍率对照|全图|逐片测量|
|---|---|---:|---|---|---|
|2XL|图层 1-24 · L2|1122|[局部](../../output/tests/artifacts/images/style3fix-2XL-detail.png)|[总览](../../output/tests/artifacts/images/style3fix-2XL-overview.png)|[数据](../../output/tests/artifacts/data/style3fix-2XL-distance.json)|
|3XL|图层 1-17 · L2|1112|[局部](../../output/tests/artifacts/images/style3fix-3XL-detail.png)|[总览](../../output/tests/artifacts/images/style3fix-3XL-overview.png)|[数据](../../output/tests/artifacts/data/style3fix-3XL-distance.json)|

两份单件 HTTP 导入、导出和批量 process_one 均实跑。每份由 36 个载体、46 环变为 26 个载体、26 闭环。18 份路径资源逐锚和双柄匹配。两入口同尺寸输出字节一致。原有 26 个主版蒙版逐字节不变，无新增偏移。[回读日志](../../output/tests/artifacts/logs/style3fix-audit.log) · [73 项测试](../../output/tests/artifacts/logs/style3fix-final-tests.log) · [款式 2 干净 psalpha 对照字节一致](../../output/tests/artifacts/logs/style2-double.log)。

按文档原像素坐标采样真实贝塞尔曲线。3XL 组 16 右尖距成品约 0.93 px。x 为 800、950、1100、1200 的左右 1 px 窗口内取上沿，旧内环下偏约 8.1 至 9.7 px，修后差不超过 0.34 px。按新版曲线样点到生产成品最近样点的单向距离，组 16 整片最大值为 2XL 2.433 px、3XL 1.83 px。全版仍有既有差异，2XL 图层 1-18 最大 13.947 px，3XL 图层 1-5 最大 8.382 px。只确认重复描边消除，不判全版几何通过。

复核可运行 `py -3 -B -X utf8 output/tests/artifacts/scripts/style3fix_audit.py` 和 `py -3 -B -X utf8 output/tests/artifacts/scripts/style3_double_audit.py --preview`（预览模式仅模拟旧主层，正式测量使用无参数模式）。旧服务需要重启，独立测试仓库未同步。未提交、未推送，原尖臂 F-01 保持阻塞。
