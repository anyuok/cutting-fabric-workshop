# 第 6 轮独立评审：验证三处小修 + 修正评审产物格式

角色：第 6 轮独立攻击者（general-purpose-1）。任务：(1) 独立验证提议者本轮三处修改；(2) 修正 `critic.json` 的 `verifiedBy` / `status`，让门禁能正确判定。

被评审代码：`src/plugin-service/app/psd_import.py`、`src/plugin-service/app/psd_export.py`、`src/plugin-service/tests/test_psd_source_export.py`

本轮新增探针（均在 `E:/tmp/critic/`）：`r6_mem.py`、`r6_mut.py`、`r6_skip.py`；复跑第 5 轮探针 `r5_all.py`、`r5_b.py`、`r5_e.py`。

## 0. 基线

```
cd src/plugin-service
python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples \
  tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export
-> Ran 62 tests in 66.151s  OK          （第 5 轮为 61 条）
python -m unittest tests.test_psd_source_export
-> Ran 24 tests in 0.787s  OK          （第 5 轮为 23 条）
```

## 1. 修改 #1：内存护栏 `CARRIER_TRANSPARENCY_MAX_PIXELS`

**结论：有效。**

`psd_import.py:365-378` 现在先读 `layer.bbox`，面积 > 32,000,000 直接返回 `None`，不调用 `numpy()`。

```
PYTHONPATH=. python E:/tmp/critic/r6_mem.py
```

| 场景 | 第 5 轮 | 第 6 轮 |
| --- | --- | --- |
| A1 12000x10000 四片，`_carrier_shaped_layers` 峰值 | 3840MB | **960.7MB** |
| A1 `read_regions` 峰值（抑制 ON / OFF） | 4214MB / 776MB（5.4×） | **1334.7MB / 776.0MB（1.72×）** |
| A2 近全画布载体，`_carrier_shaped_layers` 峰值 | 3490MB | **0.0MB** |
| A2 `read_regions` 峰值（ON / OFF） | — | 3169.3MB / 3169.3MB（1.00×） |

A2 的 3169MB 峰值在抑制关闭时完全相同，说明它来自源图层（11000x9000）本身的读取，与载体判定无关。**4GB 级尖峰已消除。**

大尺寸载体形态图层仍被正确跳过（`None` 分支）：

```
A1 carriers: (4,'q0 · L0 · 路径',(399,599,6401,5601)) area=30022004 >guard=False -> True
             (7,'q3 · L3 · 路径',(0,0,12000,10000))  area=120000000 >guard=True  -> None
A1 _carrier_shaped_layers shaped=[4, 5, 6, 7]
A1 read_regions ON regions=4 skipped=['q0 · L0 · 路径','q1 · L1 · 路径','q2 · L2 · 路径','q3 · L3 · 路径']
A2 shaped=[1]  skipped=['q0 · L0 · 路径']
```

边界精确（`r6_skip.py C3`）：`3200x10000 = 32,000,000` 仍判定 `True`；`3201x10000 = 32,010,000` 返回 `None`。

**副作用（新 finding CVM-006-R6-01，P3 advisory）**：护栏把「无法判定」等同于「透明」，超大面积的**不透明**载体形态图层现在也会被抑制。

```
r6_skip.py C4（12000x10000，11000x9000 不透明 + 矢量蒙版 + ' · 路径'，area=99,000,000）
  WITH guard    shaped=[1]      -> regions=['p0'] skipped=['guide · 路径']
  WITHOUT guard shaped=[]      -> 护栏前不抑制
```

第 5 轮漏掉的原因：第 5 轮只测了 12k 文档的内存峰值（`r5_d.py` D1/D2），并把「`numpy()` 无法判定 → 仍抑制」记为方向安全（C09），但从未构造「超大面积且不透明」的载体形态图层；第 5 轮 B4 的「OPAQUE carrier」是小尺寸图层，护栏当时不存在，该组合不可触发。

## 2. 修改 #2：被抑制的载体形态图层进入 `skipped_layers`

**结论：有效。**

```
PYTHONPATH=. python E:/tmp/critic/r6_skip.py
```

```
C1 regions=[('panel', 0, 'alpha')]
   skipped_layers=['my guide · 路径']
   suppressed name reported: True
   other fields intact: width=200 height=120 auto_count=1 warnings=1
C2 regions=['panel']  skipped_layers=['panel · L0 · 路径']  piece preserved: True
```

`r5_b.py B3` 的 `skipped_layers(ON)` 由第 5 轮的 `[]` 变为 `['my guide · 路径']`；`r5_all.py S13` 的 `skipped` 由 `['my guide · 路径']` 变为 `['my guide · 路径','p0 · L0 · 路径','p1 · L0 · 路径','p2 · L0 · 路径']`。

未破坏既有测试与其余字段：全量 62 tests OK；`skipped_layers` 在生产代码零消费者（grep 仅命中 `psd_import.py:505` 的返回值与 `tests/test_auto_psd.py:122-123`、`tests/test_psd_source_export.py:226` 三处测试断言）。

注意：`suppressed` 判定现在先于 `is_visible()`，因此**隐藏**的载体也会出现在 `skipped_layers`（`r5_all.py` S3/S4）。不丢片结论不变（regions 与基线一致）。

## 3. 修改 #3：死代码与新测试

**结论：部分有效。**

死代码：`psd_import.py` 中未使用的 `from app.psd_export import CARRIER_SUFFIX` 已移除（`r5_e.py E3` 打印 `psd_import uses CARRIER_SUFFIX in code: False`；grep 确认 `CARRIER_SUFFIX` 仅在 `psd_export.py` 出现）。

未修的三项：

```
grep -rn "parse_path_resource(" src/plugin-service/app/*.py   # 排除 def 与 _parse_path_resource_name 后无命中
psd_export.py:106-108  "The source index travels in the name, so a re-import can locate the source layer"   # 仍为假陈述
psd_export.py:143      "re-import de-duplicates carriers by piece name instead"                            # 仍为假陈述
```

因此 CVM-006-R5-02 保持 `advisory`。

## 4. 变异验证：新测试能否捕获三个条件各自的缺失

```
PYTHONPATH=. python E:/tmp/critic/r6_mut.py
```

（monkeypatch `app.psd_import._carrier_shaped_layers`，每次只去掉一个条件，跑 `tests.test_psd_source_export` 24 条）

| 变异 | 失败数 | 失败用例 |
| --- | --- | --- |
| 基线（未改动） | 0 | — |
| M1 抑制整体关闭 | **7** | 含 `test_carrier_detection_conditions_are_load_bearing` + 6 条往返契约测试 |
| M2 去掉**后缀**要求 | **1** | `test_carrier_detection_conditions_are_load_bearing [missing suffix]` |
| M3 去掉**矢量蒙版**要求 | **1** | `test_carrier_detection_conditions_are_load_bearing [missing vector mask]` |
| M4 去掉**透明**判定 | **1** | `test_carrier_detection_conditions_are_load_bearing [opaque]` |
| M5 去掉**非组**要求 | **0** | — |

`r5_e.py E2` 独立复现同一结果：`M3 transparency check dropped → 1 失败 [opaque]`、`M4 vector-mask requirement dropped → 1 失败 [missing vector mask]`、`M5 groups no longer excluded → 0 失败`。

**后缀 / 矢量蒙版 / 透明三个条件各自都是 load-bearing，新测试能捕获回归。非组条件仍零覆盖**（第 5 轮 R5-03 suggestion 的 (c) 未落地），故 CVM-006-R5-03 保持 `advisory`。

## 5. 第 5 轮已确认有效的项是否被破坏

**全部未破坏。**

```
PYTHONPATH=. python E:/tmp/critic/r5_all.py
PYTHONPATH=. python E:/tmp/critic/r5_b.py
PYTHONPATH=. python E:/tmp/critic/r5_e.py
```

| 项 | 结论 | 关键输出 |
| --- | --- | --- |
| C01 往返翻倍 | 未破坏 | S1 单片 5 轮 `regions=['panel']`（layers 2→6）；S2 合并 3 片 5 轮 `regions=['panel']`（layers 5→21）。`STABLE: True` |
| C02 隐藏静默丢片 | 未破坏 | S3 `regions=[('panel',0,'alpha')]`；S4 三次均 3 条 alpha、`MATCH=True`；S5 `MATCH=True` |
| R2-01 误删用户图层 | 未破坏 | S6 `survived: True`、`pixels preserved: True`；S7 `user layer survived export: True` |
| R2-02 索引错指 | 未破坏（不再适用） | S8 `carrier 'panel · L1 · 路径' declares L1 -> layer at that index = 'panel' (is_group=False, is_carrier=False)` |
| R2-03 组源图层 | 未破坏 | E1 连续 4 轮 `regions=[('panel',0,'vector'),('panel',1,'alpha'),('nest',2,'alpha')]`，layers 4→7，条数不增长 |
| R3-01 CMYK 假阴性 | 未破坏 | S10 `CMYK region counts per round=[0,0,0] changed_px=0 carriers=3 carrier_alpha_max=[0.0,0.0,0.0] shaped=[1,2,3]`；`GRAYSCALE=[1,1,1] changed_px=0` |
| R3-02 隐藏回退重复 | 未破坏 | S4 隐藏任一载体均 3 条、无后缀名、layer_index 指向源图层 |
| R4-01 去重吞片 | 未破坏（不再适用） | S12 `SAME: True`；S12b `SAME: True` |
| R4-02 外来载体毒化整篇 | 未破坏 | B2 导出前后均 `[nest-1,nest-2,nest-3]`、`auto=3`；B2b 对照组完全相同 |
| 导出侧零像素变化 | 未破坏 | S6 `pixels preserved: True`；S10 `changed_px=0`（CMYK 与 GRAYSCALE） |
| DH1036 五片同层 | 未破坏 | S17 `5/5 read back exactly: 5/5`；`r6_skip.py C5` `5/5` |
| 19 片槽位耗尽 | 未破坏 | S16 `read_piece_paths p18: 1`；`r6_skip.py C5` `regions=['panel']` |
| legacy 读回 | 未破坏 | `r6_skip.py C5` `legacy vector-mask readback: 1 path(s), 4 anchors`；`test_legacy_vector_mask_readback_still_works` 通过 |

B4 全部 false-negative 变体与第 5 轮一致（不透明载体 / 1 个 alpha=1 像素 / raster mask / 组长得像载体 / 组内容体 / 隐藏组 / 250 字符长名 / 后缀缺前导空格）。

## 6. 评审产物格式修正（门禁误判根因）

根因：`scripts/adversarial-review.mjs:91`

```js
const pendingReview = findings.filter((item) => item.status === 'fixed' && item.verifiedBy !== critic.identity);
```

第 5 轮把 `verifiedBy` 写成探针清单字符串，与顶层 `identity` 不逐字相同，12 条 `fixed` 全部被判为「待复核」，其中 8 条 P1 计入阻塞 → BLOCK。

修正（`E:/tmp/critic/r6_write.py`）：

1. 29 条 findings 的 `verifiedBy` 全部改为与顶层 `identity` 完全相同的字符串
   `general-purpose-1 (independent critic, no self-review)`。
2. status 逐条复核，与第 5 轮结论一致：
   - 7 条「已消除」P1（C01 / C02 / R2-01 / R2-03 / R3-01 / R3-02 / R4-02）→ `fixed`；C04 亦为 `fixed`
   - 2 条「不再适用」P1（R2-02 索引错指、R4-01 去重吞片）→ `rejected`，并在 `evidence` 追加「该机制已按用户决策移除」及第 6 轮复核证据
   - C03 / C05 / C07 / C10 / R2-04 / R2-05 / R4-04 → `rejected`（机制已按用户决策移除）
   - CVM-006-R5-01（P2）保持 `open`——修改 #2 只让它「不再静默」，region 本身仍丢失
   - CVM-006-R5-02 / R5-03（P3）保持 `advisory`——见第 3、4 节
3. 每条 finding 追加 `round6` 复核记录；顶层追加 `round6` 汇总块。
4. 新增 CVM-006-R6-01（P3 advisory），见第 1 节。

未把任何仍真实存在的缺陷标成 `fixed` / `rejected`。

## 7. 门禁

```
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && node scripts/adversarial-review.mjs \
  --critic reviews/2026-12-05-import-carrier/critic.json
```

```
[PASS] E:\Nine_Cats\tailoring-clothes-plugin-v2\reviews\2026-12-05-import-carrier\report.md
EXIT=0
```

- 退出码 **0（PASS）**，不是 2。
- 阻塞项：**无**。
- `report.md` 的「待复核（提议者称已修复）」章节已消失（`grep -c 待复核` = 0）。
- 统计：P0 0 · P1 12 · P2 5 · P3 12；状态 fixed 12 / rejected 9 / advisory 7 / open 1。

## 8. 结论

- 三处修改：内存护栏**有效**、skipped_layers 上报**有效**、死代码与测试**部分有效**（非组条件仍零覆盖，`parse_path_resource` 与两处假 docstring 未清理）。
- 变异验证：后缀 / 矢量蒙版 / 透明三个条件各自 load-bearing，新测试能捕获；非组条件不能。
- 内存护栏引入一个新的 P3 advisory（超大面积不透明载体形态图层被抑制）。
- **open P0 = 0，open P1 = 0。** 仍 open 的只有 CVM-006-R5-01（P2，单图层 region 丢失，现已可在 `skipped_layers` 中察觉）。
