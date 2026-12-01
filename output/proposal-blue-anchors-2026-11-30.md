# 蓝色描点脱离裁片：修复方案（提议者 Proposer，2026-11-30）

> 角色：Proposer。本文只提方案，不含定级，不写"通过/不通过"，不宣称"彻底解决"。
> 未改任何 `src/` 源码、未改任务板、未改 `reviews/`、未 `git add`。
> 本文提出的改动全部是**建议**，采纳前必须按 `agent/skills/adversarial-review/SKILL.md` 由独立 Critic 评审。

---

## 0. 证据基线（本轮只读复现）

在 `src/plugin-service` 下用项目解释器复现，结果落盘于 `output/`：

| 命令 | 结果 |
|---|---|
| `./.venv/Scripts/python.exe ../../output/proposer-probe-2026-11-30.py` | 本地样本 10 个区域全部 `source='alpha'`、`has_vector_mask=False`、继承组描边 `outer_stroke=11.11`（工作像素）；路径到深色像素距离中位 `1.0`、p95 `≤2.0`，与证据包第 24 行一致 |
| `./.venv/Scripts/python.exe ../../output/proposer-measure-2026-11-30.py` | `roundtrip-test.psd` 重新读出的路径与识别路径在**同一文档坐标系**下逐锚点最近距离中位 `0.00025–0.00031px`、p95 `≤0.00042px`；导出闭环坐标无损 |
| `./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches` | `Ran 35 tests ... OK`，退出码 0 |

注意：证据包第 42 行"左袖中位 10px / p95 10.6"在本轮复现中不是独有现象——同一脚本在**图层局部坐标系**下 10 个区域的中位是 `4.47–10.71px`（左袖 `10.32`），在**文档坐标系**下是 `48–5628px`。因此该表混用了坐标系和"黑边"定义，不能直接判为导出缺陷。

---

## 1. 四个待评审问题的结论

### 问题 1：截图"脱离"来自 A 导出 PSD 路径显示 / B 旧服务 / C 当前代码？

**结论：按现有证据，C（当前代码在本地样本上）不成立；最可能是 A 与 B 的组合，但缺少用户截图对应的原始 PSD 与截取环境，必须登记为开放问题，不得据此定案。**

依据：

- 当前代码对最近上传 PSD 的输出已实测贴边：本轮 `proposer-probe` 输出 10/10 区域中位 `1.0px`、p95 `≤2.0px`（证据包第 24 行同结论）。
- 导出闭环坐标无损：`proposer-measure` 的 `compare_by_layer_index` 全部 p95 `≤0.00042px`，说明 `psd_export.py:84` 的 `(y/h,x/w)` 归一化与 `reference.py:30` 的 `*w/*h` 反归一化互逆，没有坐标缩放错误。
- 旧工坊代码无 `outer_offset` / `align_outer_ink`（证据包第 26 行），锚点数前片 249 vs 当前 87（第 25 行）；项目目录还有另一服务进程端口未确认（第 27 行）。截图锚点间距 10–20px、明显密于生产钢笔（第 19 行），与"旧代码密集锚点"方向一致。
- 截图量测蓝点到深色像素中位 `6.7px`（第 17 行），而本样本实测 `1.0px`；两者不在同一量级，说明截图不是本样本在当前代码下的输出。

**可证伪动作**：请用户提供截图对应的 PSD 与截取页面/Photoshop 环境；对同一文件跑 `proposer-probe` 同款量测。若中位仍为 1px，则截图来自旧服务或另一进程；若复现出 6.7px，则进入问题 3 的分支量测。登记为 `TODO:Q1:待确认`。

### 问题 2：两种形式的权威边界与"多线性"跳线

**结论：两种形式可以、且当前已经走同一条识别管线；权威边界是"图层自身栅格 alpha"，不是合成预览、不是别的图层的矢量蒙版。不需要新增平台契约字段。**

依据：

- `psd_import.py:171-174`：`raster=l.topil()`，取 `pixels[:,:,3]` 作为 alpha；`source` 只在 `151-154` 生成页面预览图，**不参与路径识别**。
- 形式 1（整合成一个文件）：`psd_import.py:186-194`，`_merged_piece_alphas`（`103-127`）按连通域拆岛，逐岛 `mask_paths(piece, 1., align_outer_ink=True, outer_offset=outer_stroke)`。
- 形式 2（分开带描边）：`psd_import.py:195-201`，单块裁剪后调用**完全相同的** `mask_paths(..., align_outer_ink=True, outer_offset=outer_stroke)`。
- 分流条件是本地从 PSD 结构算出的 `len(pieces)>1`（`psd_import.py:187`），不是用户选择、也不是新契约字段。

"多线性"不是识别跳线，而是页面叠加了三套线：`main.js:7`/`14` 蓝色蒙版 `#6166e6`、`main.js:11` 白色钢笔线 `#f9ffff`、`interaction.js:53` 绿色导入轮廓 `#217654`。证据包第 18 行描述的"蓝线—黑带—白片"正是这套叠加。应避免把合成预览喂给 `mask_paths`（当前代码已经如此），不要把 UI 叠线当成轮廓来源。

### 问题 3："关闭描边效果再识别，导出再打开"是否可行、是否已实现

**算法等价**：描边作为图层/组效果是**后期渲染**，不在 `l.topil()` 的栅格 alpha 里。因此"关闭描边做识别"等价于：以**无效果 alpha**为识别输入，并**不做外扩补偿**，路径落在白片外沿；描边在 PSD 重开时由 Photoshop 渲染在路径外侧。

**是否已实现**：一半已实现，一半是反向实现。

- 已实现：`psd_import.py:171-174` 用 `l.topil()` 取无效果 alpha；`_layer_outer_stroke_width`（`22-37`）从效果链反推外描边宽度。`test_auto_psd.py:13-37` 已覆盖总开关、CENTER、缺位置、INSIDE 四种情况并通过（本轮 35 tests OK）。
- 反向实现：`psd_import.py:185,190,199` 把该宽度作为 `outer_offset` 传给 `mask_paths`，`curve_fit.py:629-630` 用 `_expanded_outer_mask` 把轮廓外推到黑带外沿。这不是"关闭描边"，而是"把描边几何补偿回路径"。

**最小改动**：字面意义的"不补偿"只需把 `psd_import.py:190,199` 的 `outer_offset=outer_stroke` 改为 `outer_offset=0`（`align_outer_ink` 同时失效）。**不建议作为默认**：本样本 `outer_stroke=11.11px`，改后路径会从实测 1px 贴边变成约 11px 内缩，属于回归。

真正缺失的是**描边为绘制像素而非图层效果**这种形式：此时 `_layer_outer_stroke_width` 返回 0，路径贴 alpha 外沿，而墨带在 alpha 内侧，视觉上就会出现"线在带外"。最小改动不是改契约，而是在 `psd_import.py:185` 附近增加一个**像素量测得到的 offset 候选**：对 `alpha` 边界向内的深色带做宽度测量，仅在量测稳定时用它替代 `outer_stroke`。此项必须先由独立 Critic 评审，且需补测试后才可采纳。

### 问题 4：验收证据与任务板字段

**验收命令**（在 `src/plugin-service` 下，照抄即可）：

```bash
./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches
./.venv/Scripts/python.exe -m unittest tests.test_psd_contour_regression
./.venv/Scripts/python.exe ../../output/proposer-probe-2026-11-30.py
./.venv/Scripts/python.exe ../../output/proposer-measure-2026-11-30.py
node scripts/adversarial-review.mjs --critic reviews/<date>-blue-anchors/critic.json --proposer reviews/<date>-blue-anchors/proposer.json
```

**预期证据形态**：单测退出码 0；`test_psd_contour_regression` 在真实 2XL.psd 存在时不得跳过；`proposer-probe` 的路径到深色像素中位 ≤2px、p95 ≤3px；`proposer-measure` 的闭环锚点最近距离 p95 ≤0.01px；对抗评审无未关闭 P0/P1（存在时脚本退出码 1）。

**任务板**：只可在 `docs/07-计划/插件实现任务板-v0.1.md` 的 P-09 证据栏写入"用哪张 PSD、哪条边、哪条命令、量测数值"，状态最多改为"待验证"。不得标完成；P-09 证据栏当前为`【待填】`（任务板第 25 行），本次不代填。

---

## 2. 若左袖/贴布/前片偏离是真实缺陷：根因与可证伪量测

**结论：不是坐标缩放，也不是"导出把路径写错"。最可能是量测坐标系/墨带定义混用，叠加"描边是绘制像素而非效果"这一输入形式。**

排除坐标缩放的证据：`proposer-measure` 中 10/10 区域识别路径与回读路径在同一文档坐标系下最近距离 p95 `≤0.00042px`。`psd_export.py:84` 的归一化与 `reference.py:30` 的反归一化互逆；`test_psd_source_export.py:11-27` 已断言原尺寸写入与 `layer_paths` 回读一致。

排除"预览渲染即缺陷"的证据：`psd_export.py:41-70` 对大于 `8_000_000` 像素的文档跳过重合成，`134-136` 对纯矢量写入设 `_updated=False`；`test_psd_source_export.py:29-40` 断言存储预览与强制合成逐像素 `atol=1`。因此预览差异是可预期的，不能单独当作路径缺陷。

**可证伪量测方法（三步，缺一不可）**：

1. **闭环同一性**：把识别路径按 `work_size` 归一化再乘原尺寸，与 `layer_paths(l, psd.size)` 回读路径比较；若 p95 >0.01px，才是导出坐标缺陷。
2. **同帧墨带距离**：用 `cv2.distanceTransform` 对 `l.topil()` 的深色像素（`gray<90`）测距，路径必须从**文档坐标减去 `l.left/l.top`** 后再测；不得用 `layer_paths` 的文档坐标直接对图层局部栅格测距。
3. **效果开关对照**：复制 PSD，把组描边 `enabled=False` 后重测；若距离变化量≈`outer_stroke`，说明是效果渲染差异；若不变，则是绘制墨带/alpha 边界问题，进入问题 3 的第二分支。

判定门槛：只有步骤 1 失败，或步骤 2/3 在**同一帧、同一墨带定义**下仍出现单块偏离且可稳定复现，才承认是真实导出缺陷。否则登记为量测口径问题，不改识别代码。

---

## 3. 建议修改清单（均未执行）

| 文件 | 位置 | 建议动作 | 目的 |
|---|---|---|---|
| `src/plugin-service/app/psd_import.py` | `_layer_outer_stroke_width`（22-37） | 不改语义；仅补一条"描边为绘制像素"的量测候选函数 | 覆盖无效果描边形式 |
| `src/plugin-service/app/psd_import.py` | `read_regions`（185-200） | 优先使用实测 offset；`outer_offset` 保持可选，默认不变 | 避免 11px 内缩回归 |
| `src/plugin-service/app/curve_fit.py` | `_expanded_outer_mask`（609-612）、`mask_paths`（615-654） | 不改；仅补一条 `outer_offset` 与 alpha 边界关系的断言测试 | 锁住外推行为 |
| `src/plugin-service/app/psd_export.py` | `_paths_to_curves`（73-87）、`annotate_psd`（92-138） | 不改 | 已证明坐标无损 |
| `src/plugin-web/app/main.js` | `render`（11）、PSD 导出分支（58-71） | 可选：仅在 `importedPsd.autoCompleted` 时减少叠线 | 缓解"多线性"视觉误判，需单独评审 |
| `src/plugin-web/app/interaction.js` | `completeImportedPsd`（36-50）、`importedOutlineRender`（51-55） | 同上，可选 | 同上 |

**新增测试名**（建议放在 `src/plugin-service/tests/`）：

- `test_roundtrip_paths_match_recognition_in_document_coordinates`
- `test_page_work_path_to_ink_band_within_tolerance_on_real_psd`（样本缺失时 skip，skip 不算通过）
- `test_painted_ink_stroke_does_not_use_effect_offset`
- `test_merged_and_separate_forms_share_mask_paths_parameters`
- 前端可选：`test_imported_outline_and_pen_path_do_not_stack`（`src/plugin-web/tests/`）

---

## 4. 必须保留的门禁

1. **对抗性评审**：本方案及后续任何代码变更，须由独立会话 Critic 按 `agent/skills/adversarial-review/SKILL.md` 逐项审查；未关闭 P0/P1 不得进入下一步，不自我评审、不定级。
2. **任务板不得标完成**：P-09 状态不得写"完成"；最多"待验证"，并写明 PSD、边、命令与量测值。证据栏`【待填】`不由本会话代填。
3. **不改契约**：不动 `manifest.yaml`、`contracts/openapi.yaml`、`contracts/platform/`；不为两种输入形式新增字段。
4. **不 git add**：本会话不暂存、不提交；`output/` 下临时量测脚本只作为证据，采纳为正式测试前需单独任务书与评审。

## 5. 开放问题

- `TODO:Q1:待确认`：截图对应的原始 PSD 文件与截取环境（页面 / Photoshop / 旧服务）。
- `TODO:Q2:待确认`："分开带描边"里的描边是图层效果还是绘制像素；需用问题 3 步骤 3 的效果开关对照确认。
- `TODO:Q3:待确认`：页面预览的"多线性"是否需要单独 UI 改动，还是仅需向用户说明叠线含义。
