# 第 5 轮独立评审：导入侧最简方案（只跳过承载形态图层）

角色：第 5 轮独立攻击者（general-purpose-1）。任务：验证「放弃完整往返、导入侧只保留一条规则：跳过承载图层」是否收敛、是否消除此前全部 P1。

被评审代码：`src/plugin-service/app/psd_import.py`、`src/plugin-service/app/psd_export.py`、`src/plugin-service/tests/test_psd_source_export.py`

## 0. 基线与探针可用性

```
cd src/plugin-service
python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples \
  tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export
-> Ran 61 tests in 65.926s  OK
python -m unittest tests.test_psd_source_export
-> Ran 23 tests in 0.660s  OK
```

前四轮探针全部在 import 行失败，这本身即证明旧机制已删除：

```
p1_roundtrip / p2_layerindex / p3_risks / p4_trigger / p5_geometry / p6_downscale /
r2_new / r2_shift / r3_a / r3_d / r4_new / r4_new2 / r4_b / r4_c / r4_d
  -> ImportError: cannot import name '_path_carriers' from 'app.psd_import'
r3_b / r3_c
  -> ImportError: cannot import name '_is_blank_carrier' from 'app.psd_export'
```

因此本轮改写为只依赖公开契约（`read_regions` / `annotate_psd` / `read_piece_paths` / `_carrier_shaped_layers`）的新探针：`r5_all.py`、`r5_b.py`、`r5_c.py`、`r5_d.py`、`r5_e.py`（均在 `E:/tmp/critic/`）。

## 1. 逐条复跑前四轮 P1

```
PYTHONPATH=. python E:/tmp/critic/r5_all.py
PYTHONPATH=. python E:/tmp/critic/r5_b.py
PYTHONPATH=. python E:/tmp/critic/r5_e.py
```

| P1 | 结论 | 关键输出 |
| --- | --- | --- |
| **C01** 往返翻倍 | **已消除** | S1 单片 5 轮 `regions=['panel']`（layers 2→6）；S2 合并 3 片 5 轮 `regions=['panel']`（layers 5→21）。`STABLE: True` |
| **C02** 隐藏静默丢片 | **已消除** | S3 隐藏全部载体 `regions=[('panel',0,'alpha')]`；S4 分别隐藏 front/back/side，三次均 3 条 alpha、`MATCH=True`；S5 隐藏『裁片路径』组 `MATCH=True` |
| **R2-01** 误删用户图层 | **已消除** | S6 不透明 `guide · 路径`：`survived: True`、`pixels preserved: True`；S7 全透明+矢量蒙版 `my guide · 路径`：`user layer survived export: True` |
| **R2-02** 索引标签错指 | **不再适用** | 读侧零消费者（`parsed[1]` 在生产代码无引用）。S8 仍确认标签正确：`carrier 'panel · L1 · 路径' declares L1 -> layer at that index = 'panel' (is_group=False, is_carrier=False)` |
| **R2-03** 组源图层 | **已消除** | E1 连续 4 轮 `regions=[('panel',0,'vector'),('panel',1,'alpha'),('nest',2,'alpha')]`，layers 4→7，条数不增长 |
| **R3-01** CMYK 假阴性 | **已消除** | S10 `CMYK region counts per round=[0,0,0] changed_px=0 carriers=3 carrier_alpha_max=[0.0,0.0,0.0] shaped=[1,2,3]`；`GRAYSCALE=[1,1,1] changed_px=0` |
| **R3-02** 隐藏回退重复 | **已消除** | 回退分支已删除。S4 隐藏任一载体均 3 条、无后缀名、layer_index 指向源图层 |
| **R4-01** 去重吞片 | **不再适用** | 去重已删除。S12 同名同源 2 片 `SAME: True`；S12b 同名异源 2 片 `SAME: True` |
| **R4-02** 外来载体毒化整篇 | **已消除** | B2 真实 3 岛拼版 + 外来载体形态图层：导出前后均 `[nest-1,nest-2,nest-3]`、`auto=3`、`skipped=[]`；B2b 对照组（无外来图层）结果完全相同 |

补充：C03 / C05 / C07 / C10 / R2-04 / R2-05 / R4-04 因机制移除标 `rejected`；C04 / C06 / C08 / C09 / R3-03 复跑未破坏。

## 2. 导出侧是否未受影响

**未受影响。** 导出代码路径无改动（`_drop_previous_export` 只删路径资源、`annotate_psd` 不删图层），行为复测与第 4 轮一致：

- 用户图层存活且像素保留（S6 / S7）
- L 标签指向真实源图层（S8）
- CMYK / GRAYSCALE `changed_px=0`、载体 `alpha_max=0.0`（S10）
- 19 片槽位耗尽仍可 `read_piece_paths` 读回（S16 `read_piece_paths p18: 1`）
- DH1036 五片同层 `5/5 read back exactly: 5/5`（S17）
- 文档级路径资源读回正常（S12 `resources: [(2000,'Cut 001 | panel-320e00e73a | layer 0'),(2001,'Cut 002 | … | layer 0')]`）

唯一变化：`psd_export.py:143` 与 `:108` 两处 docstring 因导入侧机制删除而变成假陈述（见 R5-02）。导出行为本身零变化。

## 3. 攻击 `_carrier_shaped_layers`

### 3.1 误判（false positive）—— 确认可触发，R5-01（P2）

```
r5_b.py B3:
  suppression OFF regions=[('nest-1',0,'alpha'),('nest-2',0,'alpha'),('nest-3',0,'alpha'),('my guide · 路径',1,'vector')]
  suppression ON  regions=[('nest-1',0,'alpha'),('nest-2',0,'alpha'),('nest-3',0,'alpha')]
  silently dropped: [('my guide · 路径', 1, 'vector')]
  skipped_layers(ON)=[]  warnings(ON)=['自动描边过滤了微小透明孔洞…','检测到合并拼版图层，已按连通域拆成 3 片']
r5_b.py B3b:  'cutline · 路径' 由 2 条变 1 条
```

触发条件：非组 + 名字以 ` · 路径` 结尾 + 有矢量蒙版 + 透明通道全 0（或 `numpy()` 无法判定）。后果：该图层自身的 vector region 静默消失，`skipped_layers` 与 `warnings` 均无提示。

端到端复测（`server.py:300` 的 `metadata['layers']=[r['layer_index'] for r in regions]` → `annotate_psd` 的 `allowed_indices`）：

```
read_regions regions=[('panel',0)]  metadata.layers=[0]
exported layers: [(0,'panel','visible'),(1,'my guide · 路径','visible'),(2,'panel · L0 · 路径','visible')]
```

用户图层在导出后仍 visible，损失范围仅限「导入结果少一条 region」，未升级为「用户图层被隐藏」。

前四轮漏掉的原因：前四轮的 `_path_carriers` 带证据门（L 标签 / 本模块路径资源 / 源索引可解析），外来图层会被挡在机制之外，只会「多出一条 region」；本轮删除全部证据门后，形态判定成为唯一条件，外来图层从「多余 region」变成「region 丢失」。

### 3.2 漏判（false negative）—— 存在，但均属既有类别

`r5_b.py B4`：

| 情形 | shaped | regions | 判定 |
| --- | --- | --- | --- |
| 全透明载体（基线） | `[1]` | `[(panel,0,alpha)]` | 正确抑制 |
| **不透明载体（用户作画）** | `[]` | `[(panel,0,alpha),('panel · L0 · 路径',1,'vector')]` | **重复 region** |
| **载体含 1 个 alpha=1 像素** | `[]` | 同上 | **重复 region** |
| 载体 + raster mask | `[1]` | `[(panel,0,alpha)]` | 正确 |
| 名字像载体的**组** | `[]` | `[(panel,0,alpha)]` | 正确（组被排除） |
| 可见组内的载体 | `[2]` | `[(panel,0,alpha)]` | 正确 |
| **隐藏**组内的载体 | `[2]` | `[(panel,0,alpha)]` | 正确 |
| 250 字符长名 + 后缀 | `[1]` | `[(panel,0,alpha)]` | 正确 |
| 后缀缺前导空格 `panel·路径` | `[]` | 2 条 | 符合预期（导出侧始终写空格） |

另实测：`has_vector_mask()` 抛异常 → `continue` → 不抑制 → 重复 region（`psd_tools` 该方法只读 tagged blocks，触发概率极低）。

`numpy()` 抛异常 → `_carrier_is_transparent` 返回 `None` → `is False` 为假 → 仍抑制，方向安全（C09 复测：`shaped with numpy() raising: [1]`、`regions=[('panel',0,'alpha')]`）。

不透明载体导致的重复 region 在第 3、4 轮已记录（`r3_c G` / `r4_c G`），非本轮引入。

### 3.3 隐藏载体 / 组内容体 / 堆叠多轮

- 隐藏载体：同时被 `is_visible()` 与 `suppressed` 跳过，源图层照常 alpha 描边；隐藏整组同理（S3 / S4 / S5 全部 `MATCH=True`）。
- 组内容体：`is_group()` 排除组本身；组内载体按 `descendants()` 索引抑制（B4）。
- 堆叠多轮：全部满足形态条件、全部抑制，regions 恒定（S1 5 轮 / S2 5 轮 / E1 4 轮）；代价是图层数线性增长（R4-03 advisory：S2 合并布局 5 轮 layers 5→21，每轮新增 1 个空『裁片路径』组 + 3 个载体）。

## 4. 测试能否捕获回归

`r5_e.py E2` 变异测试（每次只改一个判定条件，跑 23 个源导出测试）：

| 变异 | 失败数 |
| --- | --- |
| M1 抑制整体关闭（`_carrier_shaped_layers` 返回空集） | **6** |
| M2 只抑制带 L 标签的载体（legacy 无标签载体泄漏） | 1 |
| M3 去掉透明判定（抑制所有后缀+矢量蒙版图层） | **0** |
| M4 去掉矢量蒙版要求 | **0** |
| M5 不再排除组 | **0** |
| 基线恢复 | 0 |

**主回归可捕获**（M1 → 6/23 失败：`test_export_does_not_change_reimported_pieces`、`test_group_source_layer_export_reimports_unchanged`、`test_index_tag_points_at_source_layer_when_carrier_precedes_it`、`test_merged_export_does_not_change_reimported_pieces`、`test_repeated_export_import_does_not_duplicate_pieces`、`test_slot_exhausted_export_reimports_unchanged`）。**四个判定条件中的三个零覆盖** → 新增 R5-03（P3 advisory）。

## 5. 本轮新增 finding

- **CVM-006-R5-01（P2, open）** 误判：外来载体形态图层被静默跳过，单图层 region 丢失，无 `skipped_layers` / `warnings` 提示。
- **CVM-006-R5-02（P3, advisory）** docstring 与死代码：`_drop_previous_export` 声称「re-import de-duplicates carriers by piece name」、`_carrier_name` 声称「so a re-import can locate the source layer」——两者描述的机制本轮已删除；`parsed[1]` 读侧零消费者、`parse_path_resource` 零调用、`psd_import.py:11` 的 `CARRIER_SUFFIX` 未使用（`r5_e.py E3` 打印 `False`）。
- **CVM-006-R5-03（P3, advisory）** 判定条件零覆盖（M3/M4/M5 变异 0 失败）。

## 6. 非本轮引入但需知悉

- `r5_d.py D1/D2`：**12000x10000 生产拼版上，`_carrier_shaped_layers` 单独峰值 3840MB**（4 载体）/ 3490MB（1 个近全画布载体）；`read_regions` 峰值 776MB → **4214MB（+5.4×）**，导入 5.38s → 9.24s。根因是 `_carrier_is_transparent` 对每个载体调 `layer.numpy()`，开销随载体 bbox 面积增长。非本轮引入（第 4 轮已改用 `numpy()`），但从未在 12k 文档上测量过；本轮删除证据门后该调用对所有后缀图层无条件发生。**建议在 12k 生产文档上复核内存峰值。**
- `r5_b.py B1`：CMYK 文档 `read_regions` 产出 0 个 region（源图层 `topil()` 波段 `(C,M,Y,K)` 无 `'A'`，alpha 兜底不触发）。既有限制，非本轮引入。注意第 4 轮记录「`r4_c L` CMYK 单片 round1/2/3 均 1 条」与本次实测 0 条不符。
- `annotate_psd` 仍会把源图层（含组）改名成裁片名（`psd_export.py:343`），导出前后 region 名称不同（第 1 轮起既有）。

## 7. 结论

**已收敛到可接受的风险水平。**

- 9 条既有 P1 全部关闭：7 条真正消除（C01 / C02 / R2-01 / R2-03 / R3-01 / R3-02 / R4-02），2 条因方案简化不再适用（R2-02 / R4-01）。
- **open P1 = 0**，open P2 = 1（R5-01，损失范围限于单个图层，导出侧不受影响，已端到端验证不会被隐藏）。
- 核心契约「导出文件重新导入的 regions 与导出前完全一致」在 12 类场景下全部成立：单片、合并布局、3 源 3 载体、隐藏全部/部分/整组、组源图层、同名同源、同名异源、19 片槽位耗尽、CMYK、灰度、连续 4–5 轮堆叠、外来载体形态图层共存。
- 遗留均为 advisory：图层无限累积（R4-03）、长名截断（R2-06）、docstring 与死代码（R5-02）、判定条件零覆盖（R5-03）、以及需在 12k 文档上复核的 `numpy()` 内存峰值。

findings 已写回 `reviews/2026-12-05-import-carrier/critic.json`（28 条：fixed 12 / rejected 9 / open 1 / advisory 6）。
