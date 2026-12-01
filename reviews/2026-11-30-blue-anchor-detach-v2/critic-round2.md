# 第 2 轮 Critic 复核说明（2026-11-30）

身份：`critic-independent-v2-2026-11-30`。范围：仅复核第 1 轮 F-01..F-12 的未关闭项与提议者回应，未开新战场，未新增 finding。
只改 `critic.json` 的 `status` 并新增 `note` / `verifiedBy`；`claim` / `severity` / `repro` / `evidence` / `suggestion` 原文未改。未改 `src/`、任务板、既有 reviews，未 git add。

## 结论

- fixed 8 条（F-02、F-03、F-04、F-08、F-09、F-10、F-11、F-12），均已写 `verifiedBy=critic-independent-v2-2026-11-30`。
- open 4 条（F-01 P1、F-05 P1、F-06 P2、F-07 P1），均写 `note` 说明缺什么证据。
- 门禁 `BLOCK` / exit=1，3 条 P1 未关闭，符合 SKILL.md:60 的通过条件未满足。

## 逐条复核

| ID | 判定 | 理由与缺口 |
|---|---|---|
| F-01 | **open** | 提议者承认默认口径不达标、改为 bridge 后曲线级，但 `output/proposer-v3-snap-probe-2026-11-30.json` 左袖 `after max=4.0, gt3=1`，新门槛 `>3px=0` 仍未达；其自述“如实登记未达标”。补测真实 `read_regions` 裁剪：bbox=(0,1,1621,2497)、FIT_PAD=48 → crop=(0,0,1621,2498)，span (745,1)->(736,2) 仍在框内，after p95=1.0/max=4.0/gt3=1，“裁剪可缓解”未证实。缺左袖 >3px=0 的通过证据。 |
| F-02 | fixed | `proposer-response.md:30` 写明唯一调用点 `psd_import.py:190/199`（`mask_paths` 之后、`_offset_paths`/`_scale_paths` 之前），`proposer-v3-snap-probe-2026-11-30.py:73-102` 有可执行实现；本轮源码禁改，实现阶段需复核调用顺序。 |
| F-03 | fixed | 脚本 `:79-102` 使用 `np.rint(np.asarray(node[:2],float))+PAD`、`int(labels[y,x])`、三对坐标同步平移；实跑无 TypeError/IndexError，结点恒 6 float。新增单测仅写在响应中。 |
| F-04 | fixed | 响应删除整个 dedupe，不再删点；脚本 `:73-102` 平移时归零本结点与相邻朝向手柄，8.873px 场景不再由删点触发。注意脚本另含 `flatten_bulging_spans(:49-70)`，响应摘要未提，实现规格需同步。 |
| F-05 | **open** | 目标确已改为 `_bridge_small_edge_notches` + `RETR_EXTERNAL`（脚本 `:17-27`），但 `snap()` `:73-102` 遍历 `mask_paths` 的全部 path，未按响应声称排除内孔。复现：240×200 矩形+半径 28 圆孔得 2 path，孔路径锚点 (106,72) 距外边界 52px，会被投到 (106,20)，孔几何被吞。缺仅作用于外轮廓的代码/证据与含孔回归测试。 |
| F-06 | **open** | 插角已取消，但响应指定的独立真值 `cv2.approxPolyDP(eps=2.0,True)` 实测在 bridge 后轮廓得到前片 71 / 左袖 50 / 后片 58 个“角”（用户真角 34/28/34），其中距锚点 >3px 的为 50/37/44，max min-dist 95.76/155.46/65.0；贴布 4/4 覆盖。按该真值执行“每个真角 3px 内有锚点”会失败，coverage 仍不可证伪。缺与用户真角语义一致且可通过的 epsilon/真值定义与实测。 |
| F-07 | **open** | 提议者撤销非法 `superseded_by_user_decision` 并保持旧两条 open，文本合规；但 `user-decision-2026-11-30.md` 仍无对 stroke-outset F-01/F-02 的 `accepted_risk` 人工书面签字，`reviews/2026-11-30-stroke-outset/critic.json:12,24` 仍 open，本 critic.json 也无四字段。缺人工签字的 accepted_risk finding（AGENTS.md:32、SKILL.md:60、schema:31-33）。 |
| F-08 | fixed | F-07 注记已编码进 `critic.json` 的 `claim/evidence`，`report.md` 由脚本生成，无需手改也不改门禁脚本。 |
| F-09 | fixed | `proposer-response.md:83` 明确保留 `_dense_pen_points`(:98-108) 与 `:213-216` 帧边断言，锚点 DT 仅补充，并新增手柄翻转用例；测试改写尚未落地到 src（本轮禁改）。左袖 4.0px 未达标归 F-01。 |
| F-10 | fixed | 撤销 ≥8 硬门槛，简单矩形保持 4 锚点；基线贴布 4 锚点 `path_boundary_error=0`。细分触发条件/迭代上限尚未写入可执行测试。 |
| F-11 | fixed | 根因已收窄为 `align_outer_ink=True` 且 `outer_offset<=0` 组合，引用 `critic-v2-repro` 的 87/4/106/211 与 10.46–11.0px 离边数字，与 `curve_fit.py:638,642` 一致。 |
| F-12 | fixed | `proposer.json` 含 reviewId/role/identity/findings，每条 REQUIRED 齐备；指定门禁命令实跑 exit=1（因 4 条 open），无 exit=2 格式错误。 |

## 实际运行命令与输出

在 `src/plugin-service` 下：

1. `./.venv/Scripts/python.exe ../../output/proposer-v3-snap-probe-2026-11-30.py`
   - 前片 anchors 83 / snapped 1 / before max 6.0,gt3 12 → after max 2.0,gt3 0。
   - 贴布 4 / 0 / 0。左袖 50 / snapped 0 / flattened 1 / max 4.0,gt3 1 → 未变。
   - 后片 70 / flattened 2 / max 2.8,gt3 0 → 未变。
2. `./.venv/Scripts/python.exe ../../output/proposer-v3-pipeline-check-2026-11-30.py`
   - 当前仓库（仍外推 11.1111）到 bridged 白片中位 10.77/10.30/10.63/10.82，p95 11.705/11.0/11.045/11.045，现状确实整体离边约 11px。
3. `./.venv/Scripts/python.exe ../../output/critic-round2-crop-check-2026-11-30.py`
   - `alpha shape (2498,1621) bbox (0,1,1621,2497) crop (0,0,1621,2498)`；残余 span 在裁剪内；crop curve after p95=1.0 max=4.0 gt3=1。
4. `cv2.approxPolyDP` 真角复核（内联命令）：贴布 4 角全覆盖；前片 71 角/未覆盖 50/max 95.76；左袖 50/37/155.46；后片 58/44/65.0。
5. 含孔图形投影复核（内联命令）：`paths 2 anchors per path [4, 28]`；孔路径锚点 (106,72) dist 52.0 → would snap to (106,20)。

## 门禁

命令（仓库根）：

```
node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach-v2/critic.json --proposer reviews/2026-11-30-blue-anchor-detach-v2/proposer.json --out reviews/2026-11-30-blue-anchor-detach-v2/report.md
```

- 退出码：**1**。
- 输出：`[BLOCK] ...report.md`，阻塞项 F-01、F-05、F-07（均 P1）。
- `report.md` 结论：`结论：**BLOCK**（3 条 P0/P1 未关闭）`；统计 `P0 0 · P1 7 · P2 5 · P3 0`。
- 未为通过而改任何 open 状态；F-06 为 P2 open，不阻断门禁但需在第 3 轮或人工裁决前解决。
