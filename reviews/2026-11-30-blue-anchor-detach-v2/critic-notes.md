# 独立攻击者 v2 备注（2026-11-30）

对象：`output/proposal-blue-anchors-v2-2026-11-30.md`、`output/proposer-blue-anchors-v2-2026-11-30.json`、`output/user-decision-2026-11-30.md`。
目标：贴白片边缘。本会话只写 `reviews/2026-11-30-blue-anchor-detach-v2/` 与 `output/` 临时脚本，未改 `src/`、任务板、既有 reviews，未 git add。

## 一、七维度覆盖

| 维度 | 覆盖结论 | 主要证据 |
|---|---|---|
| 1. 正确性 | 发现主路径不满足自身门槛、投影函数无调用点、伪代码不可执行、去重手柄翻转、跨边界分量投影 | F-01~F-06；`output/critic-v2-repro-2026-11-30.json`、`output/critic-v2-labelmap-2026-11-30.py` |
| 2. 数据与租户 | 本提案仅处理本地 PSD 图层 alpha 与路径，无缓存/查询键/租户字段；未引入跨用户数据面。静态检查通过，无 finding | `psd_import.py:141-210` 只读本地文件，`read_regions` 无缓存键 |
| 3. 并发与一致性 | 不涉及异步、缓存回源或重复提交；静态检查通过，无 finding | 同上；`project_anchors_to_alpha_edge` 为纯函数提议，无共享状态 |
| 4. 契约 | finding status 枚举、`accepted_risk` 必填字段、门禁命令输入格式均不合规；无契约字段变更本身 | F-07、F-08、F-12；`contracts/review-findings.schema.json:26,31-33`、`scripts/adversarial-review.mjs:8,45-49` |
| 5. 安全 | 未处理密钥、外部输入校验或日志脱敏；无新增鉴权/越权面。静态检查通过，无 finding | 提案 §3.1 仅改 `psd_import.py`/`curve_fit.py` 内部计算 |
| 6. 兼容性 | 测试改写会移除旧断言（密集钢笔、帧边裁剪、透明侧墨边），旧两条 P1 无合规关闭路径；回退策略与 warning 有描述但未落到门禁 | F-07、F-09；`test_psd_contour_regression.py:111-147,157-232`、`AGENTS.md:32` |
| 7. 可测试性 | 阈值部分可证伪、部分不可证伪（真角 epsilon 未固定）；门禁命令不可按原样执行；测试改写产生假通过 | F-06、F-09、F-10、F-12 |

## 二、重点攻击的验证数字

### 1. 三种参数独立复现（图层局部帧，48px padding，RETR_EXTERNAL 1px 边界 DT）

脚本：`output/critic-v2-repro-2026-11-30.py`；数据：`output/critic-v2-repro-2026-11-30.json`。
样本：`src/plugin-service/local_data/psd-sources/6027c61689944c7f8c47bf175aeaacf8.psd`；`prepare_pattern_alpha` 后白片 alpha。

| 裁片 | 参数 | 锚点数 | 中位 | p95 | max | >3px | path_boundary_error |
|---|---|---:|---:|---:|---:|---:|---:|
| 前片-XS | `mask_paths(alpha,1.)` | 83 | 0 | 1.0 | 6.0 | 1 | 542.517 |
| 前片-XS | `+align_outer_ink=True` | 463 | 0 | 1.0 | 1.0 | 0 | 541.970 |
| 前片-XS | `+align_outer_ink=True,outer_offset=11.1111` | 87 | 10.77 | 11.0 | 11.05 | 87 | 532.235 |
| 贴布-XS | 默认 / align_true / align_true+11.1111 | 4 / 4 / 24 | 0 / 0 / 10.46 | 0 / 0 / 11.0 | 0 / 0 / 11.0 | 0 / 0 / 24 | 0 / 0 / 11.0 |
| 左袖-XS | 默认 / align_true / align_true+11.1111 | 50 / 357 / 106 | 0 / 0 / 10.63 | 4.133 / 1.0 / 11.045 | 6.325 / 6.325 / 11.402 | 4 / 4 / 106 | 22.0 / 22.0 / 32.0 |
| 后片-XS | 默认 / align_true / align_true+11.1111 | 70 / 294 / 211 | 0 / 0 / 11.0 | 6.389 / 1.0 / 11.0 | 11.18 / 11.18 / 11.662 | 5 / 5 / 211 | 21.378 / 21.19 / 32.016 |

结论：锚点暴涨确实由 `align_outer_ink=True,outer_offset<=0` 组合触发（`curve_fit.py:638,642`），不是 `outer_offset=0` 单独导致；但默认参数只在“锚点数”上达标，左袖/后片 p95=4.133/6.389、>3px=4/5，违反提案 §6 的 p95<=2、>3px=0。
注意：`path_boundary_error` 用阈值 64 画连通域，`mask_paths` 用 `max(64,largest*.0005)`（前片约 2791）过滤，前片 9 个连通域中面积 243/183 的小岛导致该指标 542.5，属指标口径不一致，未据此单独定级。

### 2. label→像素映射与投影退化输入

- `cv2.distanceTransformWithLabels(..., DIST_MASK_PRECISE, labelType=DIST_LABEL_PIXEL)` 在 OpenCV 4.14.0 可执行。
- 5x5 方块：16 个边界像素、label 1..16 与 `np.nonzero(B)` 顺序完全一致，120 随机点中 label-1 与欧氏最近边界点 0 处不一致；真实前片 alpha：11957 个边界像素，label max=11957，`labels[B>0] == arange(1,len(xs)+1)` 为 True，120 随机点 0 处不一致、0 个平局。**映射本身可靠，未开 finding。**
- 会失败的具体输入：
  - 伪代码字面执行：`knot[:2]+pad` → TypeError；`dist[p]`（float）→ IndexError；`knot+[shift,shift]` → 8 元素结点（F-03）。
  - 三锚点 A(0,0)/B(10,0)/C(20,0)，B.outgoing=(18,-20)：删 B 后 A→C 曲线 max|y|=8.873px（F-04）。
  - 外框 y=5、方孔 y=15:45 的 10px 窄带，锚点 (30,12)：投影到孔壁 (30,14)，shift 仅 2px，<proj_max=15（F-05）。真实左袖 5 个 >2px 锚点中 4 个、后片 6 个中 6 个落在桥接缺口附近，投影会把桥接过的缺口重新拉回来（F-05）。
  - 10x10 方形真角只有 2 个被 `_sharp_corners` 找到；既有锚点距真角 1px 时，插角在 dedupe 之后产生 1px 相邻段（F-06）。贴布 `_sharp_corners` 仅 2 角，用户量测 4 角。

### 3. 贴布弧长细分与生产效果

- 贴布 4 锚点即矩形四角 `(0,0),(0,723),(238,723),(238,0)`，当前 `path_boundary_error=0`，无游离点。
- 按 `max_span=80,min_anchors=8` 插到 8 点后 chord 为 362/119.5px，仍 >80；唯一受益是锚点计数过线，视觉形态对纯矩形不变。
- 真正简单的小图形（10x10 方形，4 锚点、chord=9px）没有可插跨度，达不到 8，且不属于提案 :90 的 warning 例外。固定“≥8”对简单形状是按数字细分而非按形态需要（F-10）。

### 4. 旧 stroke-outset 两条 P1 的作废合规性

- 用户裁决 `output/user-decision-2026-11-30.md:6` 只裁决“贴白片边缘”，:12 明确“裁决不等于 F-01 已 fixed”；未点名 stroke-outset 的 F-01/F-02，未给出风险接受、缓解与回滚。
- `AGENTS.md:32` 与 `SKILL.md:60` 要求 `accepted_risk` 人工书面确认；schema:31-33 与门禁脚本:45-49 要求 approvedBy/approvalEvidence/mitigation/rollbackPlan。`superseded_by_user_decision` 不在枚举中，实跑 exit=2；缺字段的 accepted_risk 实跑 exit=2。
- 建议 write：旧 review 两条保持 open；在新 critic.json 新增两条 P1（本评审 F-07 负责该治理缺口），若人工确需关闭，须补齐四个字段并在 approvalEvidence 指向裁决原文与具体风险；report.md 是生成物，不能作为注记载体（F-08）。

### 5. 测试改写覆盖

- 现有 `test_psd_contour_regression.py:157-232` 覆盖：V 尖 ≤3 点、V 侧间距 ≥40px、零手柄、帧边裁剪（:213-216）、密集钢笔到外扩边界 p95≤1（:220-225）、白片/外沿对比（:226-227）、锚点 deviation≤2（:229-232）。
- 提案 :112-117 保留 V 尖稀疏段，但把 :193-232 全部改为锚点 DT，丢掉曲线级采样与帧边裁剪；F-04 的 8.873px 曲线鼓出会让新断言全过，是典型假通过（F-09）。
- `_xs_outer_edge_distances` 与 `test_outer_pens_follow_transparent_side_of_one_pixel_ink` 改测白片 alpha 是目标变更的合理动作，但需保留“不越过裁片实体/不被裁切”的独立断言。

### 6. 验证命令与阈值

- 实跑通过：`python -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches`（35 tests OK）；`python -m unittest tests.test_psd_contour_regression -v`（11 tests OK，含真实 XS 样本，未 skip）；`proposer-v2-probe-2026-11-30.py`、`proposer-v2-gaps-2026-11-30.py` 均可从 `src/plugin-service` 运行。
- 门禁：对象格式 critic 单独运行 exit=0；带 `output/proposer-blue-anchors-v2-2026-11-30.json` 作 `--proposer` exit=2；旧数组格式 critic exit=2；`superseded_by_user_decision` exit=2；缺字段 accepted_risk exit=2（F-07、F-12）。
- 可证伪：锚点数区间、DT 中位/p95/>3px 点数、path_boundary_error≤1.5 均可由命令复现。
- 不可证伪/需固定：真角 coverage 的 epsilon 与真角真值来源（用户 34/28/34/4 vs `_sharp_corners` 18/19/22/2）；`max_span=80` 是触发阈值还是最终保证未定义（F-06、F-10）。

## 三、未验证项

1. 未实现 `project_anchors_to_alpha_edge`；所有投影失败场景均为按伪代码构造的确定性输入推导，未做端到端源码改动后验证（本会话禁止改 `src/`）。
2. 未验证 Photoshop 导出回读闭环（`test_exported_paths_hug_white_alpha_in_document_frame` 尚未实现），未使用 Photoshop。
3. 只覆盖 XS 样本与本机合成输入；3XL、其他 PSD、多实例/切租户场景未测。
4. 未核实用户截图对应的原始 PSD 与截取环境（TODO:Q1 仍开放）。
5. 未对“生产效果”做主观视觉验收；只对锚点计数、DT 距离、曲线偏离做客观量测。
6. 未修改既有 reviews 与任务板；本评审自身仅为 findings 与备注，不含裁决。

## 四、门禁自检

`node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach-v2/critic.json --out output/critic-v2-final-gate.txt`（避免写 `report.md`），预期 BLOCK / exit=1（存在未关闭 P0/P1）。
