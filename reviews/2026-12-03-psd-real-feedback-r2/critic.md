# 独立 Critic 评审：8831/8010 真实反馈第二轮修复

结论：**PASS（复核后）**。当前实现对两份指定真实样本的目标修复有证据支持，方向/叉积符号正确；首次评审发现的 merged-nest 拓扑 P1 已增加守卫并由原 Critic 复核关闭。当前无未关闭 P0/P1，保留 1 个 P2 测试覆盖缺口。

## Findings

### F-01 — P1 fixed — merged-nest 腐蚀会改变裁片拓扑

位置：`src/plugin-service/app/psd_import.py:356-359`、`:425-434`

`_fit_pattern_paths(..., inset_edge=True)` 对每个 merged-nest 裁片统一使用 3x3 椭圆核腐蚀，唯一回退条件是整张 `fitted` 完全为空。这个条件无法发现局部窄颈断裂，也无法发现孔洞与外界打通。

只读最小复现：

- 两个实心区域用 1px 或 2px 窄桥相连：`components 1→2`，`_fit_pattern_paths` 的路径数 `1→2`；
- 内孔到外边只剩 1px 或 2px 材料桥：`holes 1→0`，路径数 `2→1`；
- 两类场景中腐蚀结果都非空，所以 `if not fitted.any()` 不会回退。

这不是仅影响 8010 的局部逻辑；`read_regions` 对任意 `len(pieces)>1` 的拼版图层都走该分支。真实 8010 最终仍是 28/28，说明该样本未触发拓扑变化，但不足以证明既有 merged-nest 安全。

修复复核：`psd_import.py:351-369` 新增 `_contour_topology`，只在 candidate 非空且腐蚀前后的外轮廓数、孔洞数完全一致时采用 1px 内收，否则按片保留原 target。新增回归分别锁定 1–2px 窄连接仍为 1 path、2px 近边材料桥仍保留 hole（2 paths）。Critic 复跑 4 项 real-feedback、2 项 bridge、2 项 merged-nest/孔洞测试，`Ran 8 tests — OK`，F-01 关闭。

### F-02 — P2 open — 没有锁定真实凸尖保护分支

位置：`output/tests/plugin-service/test_real_feedback_geometry.py:28`

新增 U 缺口测试能杀死旧实现：旧 `_real_tip_apexes` 会保护 `(196,50)`，导致缺口仍缺 273px；新实现会全部桥接。新增 inset 测试也能杀死去掉 erosion 的实现：边界由预期 `21/239` 回到 `20/240`。因此两个测试不是空测。

但将 `_real_tip_apexes` 临时替换为恒返空列表后，real-feedback、pattern-notches、psd-contour-regression 共 45 项仍全部通过。测试只约束“凹角不能保护”，没有约束“凸尖必须保护”。当前真实 8831 探针证明实现本身正确：轮廓 orientation 为 `-1`，凸尖 `(1242,23)` 的 `turn*orientation=2030>0` 被保留；凹缺口 `(318,139)` 的乘积 `-223<0` 被放行。应把该正向分支固化成测试。

## 真实证据判断

- **8831 5XL：支持目标结论。** 最终 scoped 证据在当前 `curve_fit.py` 修改之后生成，保持 10/10 路径；整体中位 Chamfer `3.133→2.901px`，右帽 `3.100→2.898px`。真实图层探针同时证明保留凸尖、放行凹缺口。整体最大 Chamfer `7.291→8.000px`，所以该证据只支持目标缺口改善，不支持“所有裁片全面变好”；任务板继续保留 P-09 人工 Photoshop 验证是必要的。
- **8010 XS：支持指定 1px 内收结论。** 最终证据在当前 `psd_import.py` 修改之后生成，保持 28/28；自动路径到源 Alpha 从 median/p95 `0/1px` 变为 `1/2px`，inside fraction 接近 1，已制作参考为 `1/1px`；整体中位 Chamfer `5.316→5.2385px`。最大值 `10.691→10.827px`，同样不能外推为所有裁片无回归。
- `fit-stages`、candidate、paper-edge-sweep 是根因/方案选择证据，生成时间早于最终代码；最终结论应以 `images/*-final-*`、`images/*-scoped-fix-*` 与本轮测试为准。所有这些 JSON 均已用 Python `json.load(..., encoding="utf-8")` 验证合法。

## 验证记录

- 新增 2 项 + 桥接专项 2 项 + 既有 55 项：`Ran 59 tests in 64.033s — OK`。
- 旧逻辑/no-erode mutation：两个新增测试分别失败，证明各自能杀死直接回退。
- no-tip mutation：`Ran 45 tests in 56.351s — OK`，形成 F-02。
- 窄连接与近边孔洞拓扑探针：稳定复现 F-01。
- F-01 修复复核：4 项 real-feedback + 2 项 bridge + 2 项 merged-nest/孔洞，`Ran 8 tests in 0.282s — OK`。

## 七维结论

| 维度 | 结论 |
|---|---|
| 契约一致性 | 未改平台字段、权限或接口；通过 |
| 数据安全 | 未发现数据泄露或跨租户问题；通过 |
| 可靠性 | F-01 已由拓扑一致性守卫和两条专项回归关闭；通过 |
| 性能 | 仅增加固定 3x3 morphology；未发现性能阻断 |
| 可测试性 | F-02：真实凸尖正向分支无 mutation 护栏；P2 |
| 可运维性 | 最终证据可定位、P-09 保持待验证；通过 |
| 兼容性 | F-01 已修复并复核；通过 |

门禁：**PASS（0 个 open P0/P1；1 个 open P2）**。
