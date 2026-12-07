# 第 2 轮独立复核 — carrier-vector-mask

- 复核者：general-purpose-1（第 2 轮，独立验证，不采信提议者说明）
- 日期：2026-12-05
- 被评审代码：`src/plugin-service/app/psd_export.py`、`src/plugin-service/tests/test_psd_source_export.py`
- 基线说明：**新缺陷的对照基线是第 1 轮工作区状态**（即被评审的 diff）。`HEAD`（dbee127）连 `read_piece_paths` / `PATH_SLOTS` 都不存在（已实测），因此不能用 HEAD 判断"是否新引入"。
- 证据脚本：`reviews/2026-12-05-carrier-vector-mask/r2/`

## 0. 前置：测试套件现状

```
cd src/plugin-service && python -m unittest tests.test_psd tests.test_psd_import \
  tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression \
  tests.test_psd_source_export
→ Ran 50 tests in 65.122s / OK
```

50 个测试全绿，但**全绿不能证明修复有效**——见 CVM-013。

## 1. 标为 fixed 的项逐条验证

### CVM-001 — fixed（有效）

第 1 轮原始 repro 原样重跑：

```
changed 0 [0 0 0 0] [0 0 0 0]
```

第 1 轮为 `changed 1680`，`[0,0,0,0] → [255,255,255,255]`。

独立脚本 `r2/v001_colormode.py`（四种色彩模式）：

```
RGB       planes=3 carrier=(42,42,4) alpha min=0.0 max=0.0 changed_px=0 bbox=(19,19,61,61)
CMYK      planes=4 carrier=(42,42,5) alpha min=0.0 max=0.0 changed_px=0 bbox=(19,19,61,61)
GRAYSCALE planes=1 carrier=(42,42,2) alpha min=0.0 max=0.0 changed_px=0 bbox=(19,19,61,61)
RGBA      planes=3 carrier=(42,42,4) alpha min=0.0 max=0.0 changed_px=0 bbox=(19,19,61,61)
   （四种模式 source_layer_pixels_identical=True, readback_paths=1）
```

根因确实消掉：`_add_path_carrier`（psd_export.py:147-148）改为 `planes=get_color_channels(psd)` + `planes+1` 通道，CMYK 拿到 5 通道，不再被 psd_tools 当成 4 个颜色平面。

### CVM-004 — fixed（有效）

第 1 轮原始 repro 原样重跑：

```
OK grayscale export len 26656
```

第 1 轮为 `ValueError: Expected 1 or 2 channels for color mode GRAYSCALE, got 4`。同根因，随 CVM-001 一并修复。

### CVM-002 — fixed（有效）

第 1 轮原始 repro 原样重跑：

```
[100.0, 9.999997615814209] expected [100,10]
index0: [9.999990463256836, 9.999997615814209] expected [10,10]
```

第 1 轮 `source_layer_index=1` 返回的是 layer0 的 `[10,10]`。`rank=0/1/2`（psd_export.py:228）生效。
**但该排序引入了反向回归，见 CVM-014。**

### CVM-005 — fixed（有效）

`r2/v005_memory.py`：

```
DH1036-prod  12598x7049 peak=279MB time=0.09s carrier_bounds=(19,19,601,601) area_frac=0.3814%
6299x6906    6299x6906  peak=143MB time=0.05s carrier_bounds=(19,19,601,601) area_frac=0.7787%
```

第 1 轮 12598x7049 峰值 **3464MB**。3GB 级尖峰消失。

全链路 `annotate_psd`（`r2/v_e2e.py`，6299x6906，5 片同源图层）：

```
export ok bytes=131356728 (source 131252976, growth +103752) peak=263MB time=0.20s
  body-1 readback=1 maxerr=0.0005
  body-2 readback=1 maxerr=0.0004
  strip-1 readback=1 maxerr=0.0004
  strip-2 readback=1 maxerr=0.0004
  strip-3 readback=1 maxerr=0.0005
```

体积增长从第 1 轮的"每片 +5.6MB"降到 5 片合计 +104KB。

### CVM-007 — fixed（有效）

第 1 轮原始 repro 原样重跑：

```
(600, 800) [('left', (20, 30, 120, 180)), ('left · 路径', (19, 29, 121, 181))]
```

第 1 轮承载图层为 `(0,0,300,400)`（面积占比 25%）。现在等于路径包围盒 (20,30)-(120,180) 外扩 1px，与矢量蒙版有效范围一致。

### CVM-010 — fixed（有效，附残留）

docstring（psd_export.py:100-105）已如实说明"源图层名本身以该后缀结尾时无法仅凭名称区分"，回退（psd_export.py:236-237）额外要求 `has_vector_mask()`。repro：

```
names= ['panel · 路径', 'panel · 路径 · 路径']
vector_mask_layers= ['panel · 路径 · 路径']
readback len= 1                     ← 正确
```

残留（不升级）：`tests/test_psd_source_export.py:47-48` 仍用裸后缀区分 sources/carriers，该场景下会得到 `sources=[]`。属潜伏问题——现有测试没有用这种源图层名。

### CVM-012 — fixed（有效）

docstring（psd_export.py:207-210）已写明"resources with any other naming are ignored"。原始 repro 仍返回 `readback 0`，但这现在是成文契约而非未记录的缺口。advisory 项，文档化即可。

## 2. 修复引入的新缺陷

### CVM-013（P2，新增）— 槽位耗尽时读回静默返回别的裁片的路径

**这是 CVM-003 修复无效的直接证据。**

`r2/v_e2e.py` + 内联脚本，19 片同源图层：

```
EXPORT OK bytes= 98678
slots_used= [2000..2009, 2990..2997]     ← 18 槽全满
carriers= 19
readback per piece: 19 片全部 len==1
MISMATCH p18 err=18.000 first=[19.99999285 19.99999523] expected=[38. 20.]
all_19_readback_geometrically_correct= False
```

诊断：

```
wanted_slug for p18 = p18-f58f9349ce
carrier named p18 exists?  True
read_piece_paths(p18, index=0)    first anchor = [19.999992847442627, ...]   ← p00 的路径
read_piece_paths(p18, index=None) first anchor = [37.99999952316284, ...]    ← p18 的路径（正确）
```

机制：18 条资源全部是 `"| layer 0"`，`index_ok` 对每一条都为真 → `candidates` 非空且 rank 全为 1 → 按槽位排序取 2000（p00）。psd_export.py:233-238 的承载图层回退**根本不可达**。

提议者"路径仍由承载图层矢量蒙版持有，read_piece_paths 回退分支新增承载图层匹配"对 19 片场景不成立。导出文件本身是对的（p18 承载图层持有正确路径），错的是读回。

**第 1 轮为何漏掉**：第 1 轮 `_set_path_resource` 槽位耗尽直接抛 `ValueError`，降级分支不可达，第 1 轮只验证了"19 片导出失败"（V11），没有验证"降级后读回是否正确"。本轮修复首次让降级分支可达，才暴露回退被 index 匹配遮蔽。

复现命令见 `critic.json` CVM-013 的 `repro` 字段。

### CVM-014（P3，新增）— rank 排序的反向回归

```
p0,idx0 -> [9.999990463256836, 9.999997615814209] (expect 10,10)   ✓
p1,idx1 -> [100.0, 9.999997615814209]              (expect 100,10) ✓
p0,idx1 -> [100.0, 9.999997615814209]   ← 问 p0，返回 p1 的几何
p1,idx0 -> [9.999990463256836, ...]     ← 问 p1，返回 p0 的几何
p0,None -> [9.999990463256836, ...]     ✓
```

修复前 `name_ok` 恒为 rank 0，名称匹配永远赢，此场景返回正确裁片。这是"index 压过 name"的直接代价，与 CVM-008 同一行代码（psd_export.py:228）。修 CVM-008 即可同时消掉本条。

**第 1 轮为何漏掉**：第 1 轮只构造了"同名不同层"场景，没有构造"不同名、索引错"场景。

## 3. 仍为 open 的项复核

### CVM-006 — confirmed，不升级

原样重跑，结果与第 1 轮完全一致：

```
2 [('panel', 'alpha'), ('panel · 路径', 'vector')]
```

同意提议者：这需要改 `app/psd_import.py`（识别承载图层、归并 region、跳过源图层 alpha 回退），超出 psd_export-only 变更范围，属独立变更需单独评审。**不应升级为 P0/P1 阻断**，但必须保持 open，并阻断任何宣称"导出文件可重新导入"的发布。

### CVM-008 — confirmed，不升级，但提议者理由不成立

仍复现（`NO-SUCH-PIECE` + `source_layer_index=0` 返回 body-1 的路径）。

提议者称"这是 DH1036 `_verify_export` 现有读回链依赖的宽松行为"。**我核对后认为该理由不成立**：`app/ai_cutline_export.py:29-42` 传入的 `source_layer_index` 与导出时一致，且随后做几何校验（`maximum > 1.0` 即抛错），从不依赖 index-only 回退。真正依赖宽松行为的是 `tests/test_psd_source_export.py:71`（用 `source_layer_index=9` 断言返回 `[]`）。

结论：仍属 P2，不升级为阻断；但建议修，且修它可同时消掉 CVM-014。

### CVM-009 — confirmed，不升级

仍复现：两片同名 `same` → `['same · 路径', 'same · 路径']`，读回只拿到第一条。同意 P2。

补充：它现在还会削弱 CVM-003 的承载图层回退——`next()` 遍历同名承载图层只取第一个，与 CVM-013 叠加。

## 4. 修复未引入新缺陷的方面（已主动检查）

### 4.1 `_carrier_bounds` 极端坐标（`r2/v_geom.py` + 内联）

```
normal           -> (19, 29, 121, 181)
negative         -> (0, 0, 121, 181)          钳到画布
beyond_canvas    -> (19, 29, 600, 800)        钳到画布
way_beyond       -> (0, 0, 600, 800)          退化为全画布
empty_paths      -> (0, 0, 600, 800)          退化为全画布
empty_sublist    -> (0, 0, 600, 800)          退化为全画布
single_point     -> (19, 29, 21, 31)          （<3 锚点会被 _paths_to_curves 拒绝，不可达）
degenerate_line  -> (19, 29, 121, 31)
with_handles     -> (0, 0, 121, 181)          手柄计入包围盒
handles_far_out  -> (0, 0, 600, 800)          保守退化为全画布
zero work size   -> (0, 0, 600, 800)
neg work size    -> (0, 0, 600, 800)
```

无除零、无负尺寸、无越界。

### 4.2 包围盒被钳制后，Photoshop 语义上路径是否仍完整

`r2/v_geom.py`（work=300x400，doc=600x800，读回按文档像素比对）：

```
case          carrier_bbox           covers  read_n  maxerr  verdict
normal        (19, 29, 121, 181)     True    1       0.000   OK
negative      (0, 0, 121, 181)       False   1       0.000   OK
beyond        (19, 29, 600, 800)     False   1       0.000   OK
way_beyond    (0, 0, 600, 800)       False   1       0.000   OK
handles_out   (0, 0, 600, 800)       False   1       0.000   OK
handles_in    (0, 0, 121, 181)       False   1       0.000   OK
```

即使承载图层像素框不覆盖全部锚点与手柄（`covers=False`），矢量蒙版路径**逐锚点零误差**读回——psd_tools 不按图层像素框裁剪矢量蒙版。锚点与手柄（`preceding`/`leaving`）都被 `_carrier_bounds` 的 `range(0,len(node)-1,2)` 计入。

残留风险（无法在本机验证，已在提议者 `risks` 中）：Photoshop 真机是否显示空白承载图层上的矢量蒙版路径，仍未经真机验证。

### 4.3 其他

- 合并布局下 2 个源图层各有 2 片时产生 2 个同名 `裁片路径` 组 — 经 `git diff` 核对，`parent=psd.create_group(name='裁片路径')` 在循环内是**未改动的既有行**，非本轮引入。
- 源图层像素零改动、composite 零变化：四种色彩模式均 `changed_px=0` 且 `source_layer_pixels_identical=True`（见 §1）。

## 5. 结论

| ID | 严重级 | 提议者 | 我的判定 |
|----|--------|--------|----------|
| CVM-001 | P0 | fixed | **fixed（有效）** |
| CVM-002 | P1 | fixed | **fixed（有效）**，但引入 CVM-014 |
| CVM-003 | P1 | fixed | **confirmed（修复无效）** |
| CVM-004 | P1 | fixed | **fixed（有效）** |
| CVM-005 | P1 | fixed | **fixed（有效）** |
| CVM-006 | P1 | open | confirmed，**不升级** |
| CVM-007 | P2 | fixed | **fixed（有效）** |
| CVM-008 | P2 | open | confirmed，**不升级**，但提议者理由不成立 |
| CVM-009 | P2 | open | confirmed，**不升级** |
| CVM-010 | P3 | fixed | **fixed（有效）**，附测试分类残留 |
| CVM-011 | P3 | fixed | **confirmed（仅部分修复）** |
| CVM-012 | P3 | fixed | **fixed（有效）** |
| CVM-013 | P2 | — | **新增** |
| CVM-014 | P3 | — | **新增** |

CVM-003 不得关闭：导出不再硬失败是真实改进，但降级后的读回是静默错误的。
`tests/test_more_pieces_than_path_slots_still_export` 只断言 `len(read)==1`，在 p18 几何错 18.0px 时仍然通过——该用例必须补几何断言，否则无法发现 CVM-013。
