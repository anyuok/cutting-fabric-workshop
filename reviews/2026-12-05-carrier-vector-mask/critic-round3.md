# 第 3 轮独立复核 — carrier-vector-mask

- 复核者：general-purpose-1（第 3 轮，独立攻击者，不采信提议者说明）
- 日期：2026-12-05
- 被评审代码：`src/plugin-service/app/psd_export.py`（重点 `read_piece_paths` 204-244）、`src/plugin-service/tests/test_psd_source_export.py`
- 证据脚本：`reviews/2026-12-05-carrier-vector-mask/r3/`（`v_main.py`、`v_edge.py`、`v_edge2.py`、`v_compare_r2.py`）
- Python：`C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe`，cwd=`src/plugin-service`

## 0. 方法

1. 第 2 轮记录里的 repro 命令**原样重跑**（CVM-013、CVM-014）。
2. 自行构造 19 片全量几何校验、CVM-002、DH1036 五片、legacy、名称不存在、槽位全占、承载图层名冲突等场景。
3. **关键防伪**：按 `critic-round2.md` 描述重建了第 2 轮的读回规则（rank=0 双命中 / 1 仅 index / 2 仅 name，按 (rank, slot) 取最小，candidates 非空即返回，承载图层回退不可达），与第 3 轮规则在 **38 个场景**上逐一对比。该重建规则确实复现了第 2 轮报告的两个缺陷（p18 err=18.0、CVM-014 err=90.0），证明模型可信。

## 1. 三条待验证项

### CVM-013 — **fixed（有效）**

第 2 轮 repro 原样重跑：

```
[37.99999952316284, 19.999995231628418] expected [38,20]
```

第 2 轮为 `[19.999992847442627, 19.999995231628418]`（p00 的路径）。现已正确。

### CVM-003 — **fixed（有效）**

`r3/v_main.py`，19 片同源图层（18 槽 + 19 承载图层）：

```
export OK slots_used=18
carriers=19
  p00 len=1 maxerr=0.0000 first=[20.0, 20.0]
  ...
  p17 len=1 maxerr=0.0000 first=[37.0, 20.0]
  p18 len=1 maxerr=0.0000 first=[38.0, 20.0]
ALL_19_GEOMETRICALLY_CORRECT = True
index=None all correct = True []
```

**每一片**都读回自己的几何，误差 0.0000px（要求 ≤1px），p18 不再是别的裁片路径。

### CVM-014 — **fixed（有效）**

第 2 轮 repro 原样重跑：

```
[9.999990463256836, 9.999997615814209] asked p0, p1 geometry returned
```

第 2 轮此处返回 `[100.0, ...]`（p1 的几何）。现已返回 p0 自己的几何。

全矩阵（`v_main.py`）：

```
  p0 idx=0    -> [10.0, 10.0]    expect [10, 10]    OK
  p1 idx=1    -> [100.0, 10.0]   expect [100, 10]   OK
  p0 idx=1    -> [10.0, 10.0]    expect [10, 10]    OK
  p1 idx=0    -> [100.0, 10.0]   expect [100, 10]   OK
  p0 idx=None -> [10.0, 10.0]    expect [10, 10]    OK
  p1 idx=None -> [100.0, 10.0]   expect [100, 10]   OK
  p0 idx=9    -> [10.0, 10.0]    expect [10, 10]    OK
  p1 idx=9    -> [100.0, 10.0]   expect [100, 10]   OK
```

8/8 通过。"名称匹配存在但索引不符"场景不再被重定向。

## 2. 是否破坏此前有效的项 — **未破坏**

| 项 | 重跑方式 | 结果 |
|----|----------|------|
| CVM-001 | `r2/v001_colormode.py` | RGB/CMYK/GRAYSCALE/RGBA 全部 `changed_px=0`、`alpha min=max=0`、`source_layer_pixels_identical=True`、`readback_paths=1` |
| CVM-002 | `v_main.py` | 两个同名 `panel` 源图层：`idx=1 -> [100.0,10.0]`、`idx=0 -> [10.0,10.0]`，仍正确 |
| CVM-004 | 第 1 轮 repro | `OK grayscale export len 26656` |
| CVM-005 | `r2/v005_memory.py` | 12598x7049 peak=279MB；6299x6906 peak=143MB |
| CVM-007 | 第 1 轮 repro | `(600, 800) [('left', (20, 30, 120, 180)), ('left · 路径', (19, 29, 121, 181))]` |
| CVM-010 | 读码 + `v_edge2.py` | 回退仍额外要求 `has_vector_mask()` |
| CVM-011 | 注入第 2 轮规则跑新测试 | 2 个新用例失败 → 新断言**确实**能捕获第 2 轮缺陷 |
| CVM-012 | `v_edge2.py` 场景 I | 外来命名资源被忽略，`z` 仍 `maxerr=0.0000` |
| DH1036 五片同层 | `v_main.py` | body-1/body-2/strip-1/strip-2/strip-3 全部 `len=1 maxerr=0.0000` |
| legacy 图层矢量蒙版 | `v_main.py` | `slots=0`，`idx=0`/`idx=None` 均 `len=1 n=4` |
| 名称不存在返回空 | `v_main.py` | `missing idx=9 -> []`；`missing idx=0 -> []`；`missing idx=None -> []` |
| 测试套件 | `python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export` | `Ran 52 tests in 64.744s / OK` |

## 3. 新读回规则的新缺陷排查

`v_edge.py` / `v_edge2.py` 实测：

```
=== A: slot boundary inside a 2-piece group (unique index hit, carrier bypassed) ===
  slots=18 pieces=19
  layer-0 resources: ['Cut 018 | a0-4e1195df02 | layer 0']
  carrier a1 · 路径 exists: True
  FAIL a1   len=1 maxerr=40.0000 first=[10.0, 10.0] expect=[50, 10]
  a1 idx=None maxerr=0.0000
  a1 idx=0    maxerr=40.0000

=== B: CVM-008 residual, unique index hit ===
  NO-SUCH-PIECE idx=0 -> len=1 first=[20.0, 20.0] (body-1 is [20,20])

=== C: piece_name=None ===
  None idx=0 -> len=0
  None idx=None -> len=0

=== D: all 18 slots pre-occupied by foreign resources -> carriers only ===
  slots=18 carriers=5 ; q00..q04 全部 len=1 maxerr=0.0000

=== F: name matches nothing, index hits many -> fallback ===
  bogus idx=0 -> [] ; bogus idx=1 -> [] ; bogus idx=None -> []

=== G: same name on 2 layers, index matches neither ===
  dup idx=0 -> [10.0,10.0] ; idx=1 -> [100.0,10.0] ; idx=5 -> [10.0,10.0] ; idx=None -> [10.0,10.0]

=== H: CVM-009 duplicate names, same layer ===
  carriers=['same · 路径', 'same · 路径'] ; readback len=1 first=[20.0, 20.0]（第 2 片应为 [50,20]）

=== I: foreign resource naming ignored ===
  z readback len=1 maxerr=0.0000 ; slots=[(2000,'Existing'),(2001,'Cut 001 | z-594e519ae4 | layer 0')]
```

### 3.1 场景 A —— 重要残留，但**不是本次修复引入的新缺陷**

`read_piece_paths` 的新规则只在"索引命中多条"时回退承载图层。若 18 槽的边界恰好落在一个 2 片组内部，则被耗尽的那一片在其 `source_layer_index` 上**只有一条**别的裁片的资源 → `len(indexed)==1` → 返回别人的路径（`a1` 读到 `a0`，误差 40px），而正确路径就在承载图层 `a1 · 路径` 上（`idx=None` 误差 0.0）。

`v_compare_r2.py` 用第 2 轮规则跑同一场景，结果**完全相同**（`r2_err=40.000 / r3_err=40.000 / verdict=same`）。因此：

- **不开新 finding**：第 2 轮行为一致，非本次修复引入。
- 归入 **CVM-008（仍 confirmed，P2，不升级）** 的残留，并在 `critic.json` 的 `round3` 字段补了这条证据。
- 附带指出：`psd_export.py:233-234` 的注释 "A name miss must never return another piece's path" 与实际行为不符（唯一索引命中时仍会返回别的裁片）。修 CVM-008（index-only 改为显式 opt-in）可同时关闭这个洞。

### 3.2 与第 2 轮规则的 38 场景全量对比

`v_compare_r2.py` 输出（节选）：

```
case                       idx    r2_err    r3_err    verdict
A exhaust+unique-idx a1    0      40.000    40.000    same
19pieces                   0      18.000    0.000     R3-BETTER      ← CVM-013
CVM-014                    1      90.000    0.000     R3-BETTER      ← CVM-014
CVM-014                    0      90.000    0.000     R3-BETTER
CVM-002                    1      0.000     0.000     same
CVM-002 idx-miss           5      nonempty  nonempty  same
CVM-008 unique-idx         0      nonempty  nonempty  same
CVM-008 two-idx            0      nonempty  empty     R3-SAFER
name-missing idx=9         9      empty     empty     same
piece_name=None idx=0      0      nonempty  empty     R3-SAFER
legacy mask                0      0.000     0.000     same
carriers-only              0      0.000     0.000     same

R3 WORSE THAN R2: []
```

**没有任何场景第 3 轮比第 2 轮更差。** 变好的三处：19 片 p18、CVM-014 双向、名称不存在且索引命中多条（现返回 `[]`）。变安全的两处：`piece_name=None`、名称不存在+多条索引命中。

### 3.3 未能覆盖的场景（如实记录）

源图层名本身为 `<piece> · 路径`（CVM-010 残留）在本工具链**不可达**：`PSDImage.new` + `create_pixel_layer(name='p · 路径')` 后 `save()` 抛 `UnicodeEncodeError: 'mac_roman' codec can't encode characters`（CJK 图层名无法编码）。故该场景只能靠读码确认——回退分支确实仍要求 `has_vector_mask()`。

## 4. 结论

| ID | 严重级 | 第 2 轮判定 | 第 3 轮判定 |
|----|--------|-------------|-------------|
| CVM-001 | P0 | fixed | **fixed（仍有效）** |
| CVM-002 | P1 | fixed | **fixed（仍有效）** |
| CVM-003 | P1 | confirmed（修复无效） | **fixed（本次有效）** |
| CVM-004 | P1 | fixed | **fixed（仍有效）** |
| CVM-005 | P1 | fixed | **fixed（仍有效）** |
| CVM-006 | P1 | confirmed，不升级 | confirmed，**不升级**（未触碰） |
| CVM-007 | P2 | fixed | **fixed（仍有效）** |
| CVM-008 | P2 | confirmed，不升级 | confirmed，**不升级**；多场景已收窄，但唯一索引命中仍返回别人路径，且会绕过承载图层回退（场景 A） |
| CVM-009 | P2 | confirmed，不升级 | confirmed，**不升级**（未变） |
| CVM-010 | P3 | fixed | **fixed（仍有效）** |
| CVM-011 | P3 | confirmed（仅部分修复） | **fixed（本次有效）** |
| CVM-012 | P3 | fixed | **fixed（仍有效）** |
| CVM-013 | P2 | 新增 | **fixed（本次有效）** |
| CVM-014 | P3 | 新增 | **fixed（本次有效）** |

**本次修复未引入任何新缺陷。** `critic.json` 的 `round3.newFindings` 为空数组。
唯一需要提醒的是：`psd_export.py:233-234` 的注释对"名称未命中"的承诺过强，唯一索引命中时仍会返回别的裁片路径（场景 A，误差 40px），与第 2 轮行为一致，属 CVM-008 残留。
