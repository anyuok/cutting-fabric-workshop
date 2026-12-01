# 描点贴白片边缘：可执行技术方案 v2（提议者 Proposer，2026-11-30）

> 依据：`output/user-decision-2026-11-30.md` 的人工裁决——**贴白片边缘**，接受路径落在黑带内侧。
> 本会话只写 `output/` 两份产物，不改 `src/`、任务板、`reviews/`，不 git add，不定级。
> 本方案取代 v1（`output/proposal-blue-anchors-2026-11-30.md`）中"贴黑带外沿"的全部目标与断言。

---

## 0. 关键实测：锚点暴涨的根因是参数组合，不是"贴白片"本身

`output/proposer-v2-probe-2026-11-30.py` 在 XS 样本上对 `prepare_pattern_alpha` 后的白片 alpha 跑四种 `mask_paths` 参数，结果（`output/proposer-v2-probe-2026-11-30.json`）：

| 参数 | 前片-XS | 贴布-XS | 左袖-XS | 后片-XS | 到 alpha 中位/p95（前片） |
|---|---:|---:|---:|---:|---|
| `align_outer_ink=False, outer_offset=0` | **83** | 4 | **50** | **70** | 0.0 / 1.0 |
| `align_outer_ink=True, outer_offset=0`（用户裁决文档用的组合） | 463 | 4 | 357 | 294 | 0.0 / 1.0 |
| `align_outer_ink=False, outer_offset=12` | 349 | 24 | 109 | 217 | 12.0 / 12.0 |
| `align_outer_ink=True, outer_offset=12`（近似当前 11.1111） | 349 | 24 | 109 | 217 | 12.0 / 12.0 |

结论：463/357/294 的暴涨来自 `curve_fit.py:638` 的 `_outer_pixel_edges` 与 `:642` 的 `refine_err=.25`，而**不是** `outer_offset=0`。直接用 `mask_paths(white, 1.)`（默认 `align_outer_ink=False`）已经在白片 alpha 上得到 83/50/70 个稀疏锚点，且中位距 0。因此主改动是**关掉 alpha 分支的 `align_outer_ink` 与外推**，不需要全局重投影。

残余问题（`output/proposer-v2-gaps-2026-11-30.json`）：>3px 锚点数前片 1（6.0px）、左袖 4（最大 6.32px）、后片 6（最大 11.18px），集中在裁剪帧边缘（坐标含 0）；贴布 4 锚点、`path_boundary_error=0`，但锚点数过少。用户量测白片真角数前片 34 / 左袖 28 / 后片 34 / 贴布 4；本轮 `_sharp_corners` 在原 alpha 上取到 18/19/22/2，说明真角计数依赖 epsilon，不能单独当门槛。

`cv2.distanceTransformWithLabels` 语义已本机验证：`labelType=DIST_LABEL_PIXEL` 的 label 是 `np.nonzero(boundary)` 返回的边界像素序列的 **1-based 序号**，可直接反查坐标。

---

## 1. 新目标的可验证定义

| 项 | 定义 | 量测口径 |
|---|---|---|
| 贴白片边缘 | 路径锚点落在**图层自身 alpha（经 `prepare_pattern_alpha` 修复后）的边界像素**上，不是合成预览的墨带外沿 | 图层局部文档帧：`l.topil()` alpha 建 48–80px padding 的 `cv2.distanceTransform`，路径按 `p/sx - l.left`、`p/sy - l.top` 换算后采样 |
| 锚点稀疏 | 前片 60–120、左袖 30–90、后片 40–110；V 尖 20px 内 ≤3 点、V 侧平均间距 ≥40px 沿用现有断言 | `read_regions()['regions'][i]['paths']` 计数 |
| 真角/V 尖保留 | 每个 `_sharp_corners(alpha)` 真角 2px 内有锚点；V 尖 incoming/outgoing 手柄落在锚点上 | 新增 `corner coverage` 断言 |
| 两种形式共用 | "整合成一个文件"（`psd_import.py:187-194` 拆连通域）与"分开带描边"（`:195-201`）都调用**同一个** alpha 分支函数，参数一致；描边宽度不再参与路径计算 | 代码审查 + 共享测试参数化 |
| Photoshop 闭环 | 导出 PSD 后矢量蒙版围绕白片；描边由 Photoshop 自身渲染，不作为识别边界 | 回读 `layer_paths` 到 alpha 的 DT 距离（同帧） |

---

## 2. 算法设计（函数级，伪代码与参数）

### 2.1 主路径：稀疏拓扑直接取自白片（无需 Canny、无新依赖）

改 `psd_import.py:185-200` 的 alpha 分支：保留 `_layer_outer_stroke_width(l)` 的调用但**只写入 warning/诊断，不再传给 `mask_paths`**；两处 `mask_paths` 调用统一改为：

```python
paths = mask_paths(alpha_crop, 1., bridge_notches=True,
                   align_outer_ink=False, outer_offset=0.)
```

对应 `curve_fit.py:638,642` 两个分支不再被 alpha 路径触发：`_outer_pixel_edges` 与 `refine_err=.25` 只保留给其它调用方，不在本链路使用。这一步即得到 83/50/70 的稀疏白片路径。

### 2.2 定点投影：只修 >2px 的锚点，不全局重投影

新增 `curve_fit.py` 函数 `project_anchors_to_alpha_edge(paths, mask, max_gap=2., pad=48, min_spacing=2., corner_tol=2., proj_max=15., min_anchors=8, max_span=80.)`：

```python
binary = (mask > 127).astype(uint8) * 255
padded = cv2.copyMakeBorder(binary, pad,pad,pad,pad, BORDER_CONSTANT, 0)
boundary = cv2.findContours(padded, RETR_CCOMP, CHAIN_APPROX_NONE)
draw 1px boundary -> B
dist, labels = cv2.distanceTransformWithLabels(255-B, DIST_L2,
                    DIST_MASK_PRECISE, labelType=DIST_LABEL_PIXEL)
ys, xs = np.nonzero(B)                      # label k -> (xs[k-1], ys[k-1])

for path in paths:
    out = []
    for knot in path:
        p = knot[:2] + pad
        if dist[p] <= max_gap:                # 已在白片边界，原样保留（保护真角）
            out.append(knot); continue
        k = labels[p]
        target = (xs[k-1], ys[k-1]) - pad
        shift = target - knot[:2]
        if norm(shift) > proj_max:            # 防止跨缺口跳线
            out.append(knot); flag_warning(); continue
        out.append(knot + [shift, shift])     # 整结点平移，手柄保持相对形状
    out = dedupe_by_label_and_spacing(out, min_spacing)   # 相邻同 label 或间距<2px 合并
    out = insert_missing_corners(out, sharp_corners(binary), corner_tol)
    if len(out) < min_anchors:                # 贴布等小图兜底
        out = subdivide_long_spans(out, boundary, max_span, min_anchors)
    result.append(out)
```

要点：

- **整结点平移**（锚点 + 两个手柄同位移），不逐点独立投影，避免曲率畸变与重复点；这与现有 `contour_path` 的零手柄钢笔风格一致（`test_auto_psd.py:48`）。
- **去重**：相邻结点若落在同一 label 或边界弧长间距 < `min_spacing=2px`，删除后者并让前一段的 leaving 手柄回到锚点；至少保留 3 点。
- **真角**：用现有 `curve_fit.py:173-192` `_sharp_corners` 取角；若角 `corner_tol=2px` 内无锚点，插入零手柄结点。因为主路径本来贴白片，实际插入量很小（见第 0 节残余点只有 1/4/6 个）。
- **小图兜底**：**不使用 Canny**（贴布 Canny 为空）；`subdivide_long_spans` 沿 `cv2.findContours` 得到的 alpha 边界弧长，在 chord > `max_span=80px` 的跨度中点插入零手柄点，直到 ≥`min_anchors=8`。真角不动，只用边界像素序列，故对 239×724 的贴布同样可用。若 alpha 轮廓本身 <3 点，返回原路径并写 warning，不静默降级。
- **无 scipy**：全部使用 `cv2.distanceTransformWithLabels`、`cv2.findContours`、`numpy`。

### 2.3 与导出衔接

不改 `psd_export.py:73-87,92-138`：路径已是工作帧坐标，`_paths_to_curves` 的 `(y/h,x/w)` 归一化与 `reference.py:30` 反归一化互逆（闭环 p95 ≤0.00042px，`output/proposer-measure-2026-11-30.json`）。描边在 Photoshop 打开时渲染在路径外侧，用户已接受路径位于黑带内侧。

---

## 3. 改动函数与测试清单（均未执行）

### 3.1 源码建议

| 文件 | 位置 | 改动 |
|---|---|---|
| `src/plugin-service/app/psd_import.py` | `read_regions:185,190,199` | 删除 `outer_stroke` 作为 `mask_paths` 参数；改为 `mask_paths(piece, 1.)` / `mask_paths(crop, 1.)`；`_layer_outer_stroke_width` 仅用于 warning |
| `src/plugin-service/app/curve_fit.py` | 新增 `project_anchors_to_alpha_edge` 及私有辅助 `dedupe_by_label_and_spacing` / `insert_missing_corners` / `subdivide_long_spans` | 实现第 2.2 节 |
| `src/plugin-service/app/curve_fit.py` | `mask_paths:638,642` | 不改行为；在 docstring 注明 `align_outer_ink=True` 旧外沿分支不再用于 PSD 一键裁片 |
| `src/plugin-service/app/psd_export.py` | — | 不改 |

### 3.2 必须改写的既有测试

- `tests/test_psd_contour_regression.py:157-232` `test_front_v_is_sparse_and_outer_pen_reaches_group_stroke_edge`：保留 `:161-191` 的 V 尖稀疏断言（≤3 点、≥40px、零手柄）；把 `:193-232` 的"外扩黑带 `expected=outside<=stroke`"整段改写为白片 alpha 断言：
  - `median(dist(pen, white_boundary)) <= 1.0`、`p95 <= 2.0`；
  - `count(deviations > 2) == 0`；
  - `len(paths[0]) <= 120`；
  - **禁止**再断言 `white_distance > outer_distances + 5`（该断言正是旧目标的体现）。
  新测试名：`test_front_v_is_sparse_and_pen_hugs_white_alpha_edge`。
- 同文件 `:111-147` `_xs_outer_edge_distances` 与 `:234-250` `test_outer_pens_follow_transparent_side_of_one_pixel_ink`：把"透明侧"改成白片 alpha 边界；新测试名 `test_outer_pens_hug_white_alpha_edge`。
- `tests/test_auto_psd.py:13-37` `test_layer_outer_stroke_width_honors_switch_and_positions`：**保留有效**——它测的是 `_layer_outer_stroke_width` 自身语义（总开关/CENTER/缺位置/INSIDE），与该函数是否驱动路径无关。补一行 docstring 说明它现在是诊断辅助；另加 `test_alpha_branch_does_not_apply_outer_stroke_to_paths`，断言 `read_regions` 的 alpha 路径不再随描边宽度变化。
- 旧任务书 `output/codex-brief-2026-11-30-xs-v-corner.md` 中"外黑边到钢笔 p95≤1px"等断言标记为历史目标（只写新文档，不改旧文件）。

### 3.3 新增测试名与断言

| 测试名 | 断言 |
|---|---|
| `test_plain_alpha_paths_are_sparse_on_white_edge` | 前片 60–120、左袖 30–90、后片 40–110 锚点；DT 中位 ≤1px |
| `test_project_anchors_to_alpha_edge_keeps_corners_and_dedupes` | 每个真角 2px 内有锚点；相邻锚点间距 ≥2px；无重复 label |
| `test_small_piece_fallback_without_canny` | 贴布锚点 ≥8；`path_boundary_error <= 1.5`；不调用 Canny |
| `test_projection_jump_falls_back_and_warns` | 人为跨缺口场景，位移 >15px 的锚点保持原位且返回 warning |
| `test_exported_paths_hug_white_alpha_in_document_frame` | 导出回读后图层局部帧 DT：前片/左袖/贴布 p95 ≤2px、>3px 点数 0 |

skip 条件：真实 PSD 不存在时 `skipTest`，报告须标注"skip 不算通过"。

---

## 4. 旧评审两条 open P1 的处理建议（不实际改 reviews）

`reviews/2026-11-30-stroke-outset/critic.json:12,24` 的 F-01/F-02 针对"总开关关闭/居中描边导致外推宽度算错"，其 P1 严重级来自**旧目标**（外推宽度直接决定路径位置）。按 `output/user-decision-2026-11-30.md:12`，人工裁决作废的是原方案目标，**不等于这两条 finding 已 fixed**。

可审计写法（由裁决者/Critic 写入新评审 `report.md`，本会话不写、不改既有 reviews）：

> `stroke-outset` F-01/F-02：目标 `贴黑带外沿` 被人工裁决作废；`_layer_outer_stroke_width` 自本方案起不再驱动 `mask_paths.outer_offset`，两条 finding 的**验收目标失效**，记为 `superseded_by_user_decision`。函数自身语义仍正确（`test_auto_psd.py:13-37` 保留），但不得据此宣称历史评审已 fixed。历史 status `open` 保持原样，供审计追溯。

前置阻塞：在新评审报告写入上述裁决注记并由 Critic 复核前，本方案的任何源码改动不得进入实现阶段。修改责任人是该评审的 Critic/裁决者，不是本会话。

---

## 5. 风险与回退（回退不是默认采纳）

| 风险 | 检测 | 回退动作 |
|---|---|---|
| 投影把真角修圆 | `corner coverage` 失败（真角 2px 内无锚点） | 丢弃投影结果，用第 2.1 步的原始稀疏白片路径（83/50/70，本就贴中位 0）并写 warning |
| 贴布细分产生锯齿 | `path_boundary_error > 1.5` 或相邻锚点 <4px | 保留 4 锚点原路径 + warning `贴布细分失败，保留稀疏形态` |
| 投影跨缺口跳线 | 单锚点位移 > `proj_max=15px` | 该锚点保持原位，其余照常；记 warning 并列入待人工检查清单 |
| 白片 alpha 无可用轮廓 | `findContours` 返回空 | 返回 `read_regions` 原有行为（含旧外扩）并写 `回退到旧外扩行为（待人工处理）`——**仅此情形允许**，且必须显式告警，不静默 |

所有回退都只在检测失败时触发，需在 `warnings` 中留痕；不把回退设为默认策略。

---

## 6. 验证命令与量测口径

```bash
cd src/plugin-service
./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches
./.venv/Scripts/python.exe -m unittest tests.test_psd_contour_regression -v   # 真实样本存在时不得 skip
./.venv/Scripts/python.exe ../../output/proposer-v2-probe-2026-11-30.py
./.venv/Scripts/python.exe ../../output/proposer-v2-gaps-2026-11-30.py
```

量测口径：**图层局部文档帧**，不是页面合成帧。步骤：`read_regions` 得到工作帧路径 → `p/sx - l.left`、`p/sy - l.top` → 在 `l.topil()` 的 `prepare_pattern_alpha` alpha 上建 48–80px padding 的 `distanceTransform` → 采样。禁止用 `output/proposer-probe-2026-11-30.py` 的页面合成帧 1px 结果作为本目标通过证据。

建议阈值（XS 样本，图层局部帧，到白片 alpha 边界）：

| 裁片 | 锚点数 | 中位 | p95 | >3px 点数 | 其它 |
|---|---:|---:|---:|---:|---|
| 前片-XS | 60–120 | ≤1px | ≤2px | 0 | V 尖 ≤3 点、侧间距 ≥40px |
| 左袖-XS | 30–90 | ≤1px | ≤2px | 0 | 真角覆盖 100% |
| 贴布-XS | ≥8 | ≤1px | ≤2px | 0 | `path_boundary_error ≤1.5px` |
| 后片-XS | 40–110 | ≤1px | ≤2px | 0 | — |

对抗性评审门禁：`node scripts/adversarial-review.mjs --critic reviews/<新评审>/critic.json --proposer reviews/<新评审>/proposer.json`（ critic/proposer 均为含 `reviewId/role/identity/findings` 的对象；未关闭 P0/P1 时退出码 1）。本方案须经独立 Critic 评审，本会话不定级、不放行；任务板 P-09 不标完成。
