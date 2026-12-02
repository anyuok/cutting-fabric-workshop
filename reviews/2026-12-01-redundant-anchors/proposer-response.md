# 提议者变更说明与逐条回应 · 2026-12-01 顺滑度剪枝

## 范围

仅改动两个 tracked 文件（`git diff --stat`：+263 / −8）：

- `src/plugin-service/app/psd_import.py`
- `src/plugin-service/tests/test_psd_contour_regression.py`

未改动 `curve_fit.py`、平台契约、`contracts/`、任务板状态位、既有 `reviews/`。未 `git add`、未提交。诊断与验证脚本只写在 `output/`。

## 变更内容

1. **`_prune_redundant_anchors(paths, white=None, tolerance=1., escape_slack=0.)`**（新增）
   - 识别零手柄节点（`flat`），保护非零手柄节点及其左右邻点。
   - 保护 `li>=3`、`lo>=3` 且夹角余弦 `<0.5` 的真角。
   - 在相邻保护角之间做 Douglas–Peucker；`deviation.max()>tolerance` 或 shortcut 相对原折线更向白片外逃逸时继续细分。
   - 删除 `<0.5px` 的非保护重复点；输出时把保留的零手柄节点归一化成 `[x,y,x,y,x,y]`。
   - `white` 为原始图层 alpha（同像素坐标系），用 `cv2.distanceTransform` 做相对逃逸守卫。

2. **调用位置**：`read_regions` 的合并拼版分支与单裁片分支，均在 `_pull_anchors_to_white_alpha` 之后、`_scale_paths` / `_offset_paths` 之前。先放在 `_scale_paths` 之后的文档坐标系会让 1px 容差在 `sx=0.6503/0.4915/0.3251` 下等价于 1.5–3px 的 alpha 像素，实测 XS `pen_out>1` 从 19 恶化到 136，已纠正。

3. **`_is_paper_pattern`**：纸白比例门槛 0.96 → 0.90，并显式排除名称含「二维码」的图层。依据 `output/scan-paper-gate-2026-12-01.txt`：全 11.27 生产源码中 0.90–0.96 区间除二维码外均为真实裁片（袖叉/袋唇/袋盖/上下领/贴布/罗纹拼版）。

4. **自动描边回退**：`l.kind=='pixel'` → `l.kind in ('pixel','smartobject')`，找回 `绳子\4XL.psd` 的「帽」（智能对象带可 `topil()` 的 RGBA 预览）。

5. **回归测试**：`test_psd_contour_regression.py` 新增 `RedundantAnchorPruningTests` 三项（0.5px 台阶直边、真角与弧线保留、真实 XS 导出无 sibling knots / 无直边台阶），并新增 `_straight_stairs(path)` 复用 `output/_make_1127.py` 报告口径。

## 确定性验证（本轮实测，均为干净进程）

| 证据文件 | 结果 |
| --- | --- |
| `output/validate-polish-final-2026-12-01.log` | 54 项单测 `OK`；XS / 2XL / 54MB 拼版 `anchor_out>0.5=0`、`anchor_out>2=0`；`pen_out>1` = 31 / 55 / 19，`pen_max` = 2.24 / 10.77 / 1.41 |
| `output/baseline-no-prune-hug-2026-12-01.log` | 关闭剪枝的基线：`pen_out>1` = 19 / 58 / 3；54MB 拼版 `anchor_out>0.5=1` |
| `output/measure-smoothness-final-2026-12-01.log` | 54 项单测 `OK`；XS/3XL/2XL `duplicates=0`、`stair_edges=0`、锚点 459 / 683 / 750 |
| `output/rerun-all-2026-12-01.log` | 51 文件全量重跑：50 pass / 1 fail、340 片中 336 片≥0.90、写出 51/51、零 error |
| `output/11.27-画路径测试报告-2026-12-01.md` | 50/51（98.0%）、336/340（98.8%）、294/340≥0.985；基线 `...before.md` 为 46/51、315/340、276/340、写出 49/51 |
| `output/smoothness-before.png` / `smoothness-after.png` | 前片-XS 130 → 112 锚点；before 图中红 X 标出被剪除的冗余锚点，after 图长斜边保持干净线段 |
| `output/diagnose-tif-registration-2026-12-01.py` / `probe-tif-scanline-2026-12-01.py` | 唯一残留 `5XL.tif` 为参考配准差异，见下 |

## 已知取舍（主动申报，不隐瞒）

剪枝会把折线弦拉直，曲线级外偏采样点 `pen_out>1` 相对无剪枝基线在 XS 由 19→31、54MB 拼版由 3→19；2XL 由 58→55 反而略降。三者的 `pen_max` 分别仅 2.24 / 10.77 / 1.41 px（2XL 的 10.77 是既有墨帽桥接，非本轮引入）。锚点级 `anchor_out>0.5` 在全部三份样本均为 0，且 54MB 拼版由基线 1 降为 0。这是「顺滑度优先」的显式取舍：多余锚点减少、直边台阶归零，代价是亚像素到 1.41px 级的曲线外偏采样点增加，未产生 >3px 的路径偏离。

## 唯一残留报告项（非工具回归）

`2. 8011\款式1-1795140865452383066\未制作\5XL.tif` 仍为 13/17。TIF 走 `detect_flat_pattern → mask_paths` 独立链路，不受本轮 PSD 侧改动影响。扫描线证据（左内袋唇 `y=3101`）：墨线 `1144–1146 / 1226–1229`，工具填充 `[1144,1229]` 精确贴墨线外缘，参考填充 `[1151,1233]` 右移约 7px。同款 `S.tif` 最佳平移 `dx=0, dy=0`、17/17 通过；`5XL.tif` 上下两组最佳平移分别为 `+5/+6px` 与 `−4px`（对齐后 IoU 0.927–0.930），方向相反，不存在可全局应用的修正量。结论：参考数据/配准差异，不作代码改动；强行平移会让路径离开源图黑线。

## 逐条回应

完整结构化回应见 `proposer.json` 的 `responses`；状态由攻击者复核后写回 `critic.json`，本文件不修改 findings。

- **CRITIC-FAST-001（P1，RDP 无限直线垂距抹掉细长凸出）**：接受并修复。`rdp()` 改用 clamped 投影的点到线段距离；新增 `test_out_and_back_narrow_protrusion_is_not_erased`。`output/repro-rdp-segment-bug-2026-12-01.py` 修复前 `kept=4 / max=100.001px`，修复后 `kept=5 / max=0.500px`、slit `0.400px`。修复后 55 项单测、validate-polish、measure-smoothness、全量 51 文件重跑全部重跑通过，数值无回归。
- **CRITIC-FAST-002（P3，缺退化几何回归）**：接受。已补不依赖外部 PSD 的 hermetic 回归；XS 聚合回归本机实际启用（`SOURCE_XS.is_file()` 为 True），另有 `output/verify-exported-psd-2026-12-01.py` 对四份真实 `工具制作` PSD 回读验证 0 重复锚点 / 0 直边台阶。

## 第 2 轮复核与门禁

攻击者第 2 轮只复核这两条，未开新战场。`critic.json` 中两条均为 `fixed` 且 `verifiedBy` 等于攻击者 identity。

```
node scripts/adversarial-review.mjs --critic reviews/2026-12-01-redundant-anchors/critic.json --proposer reviews/2026-12-01-redundant-anchors/proposer.json
[PASS] .../report.md
EXIT=0
```

`report.md`：P0 0 · P1 1 · P2 0 · P3 1，阻塞项无，P1/P3 均 `fixed（已复核）`。
