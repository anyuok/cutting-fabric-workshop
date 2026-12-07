# Critic round 3 — 2026-12-05-import-carrier

角色：第 3 轮独立攻击者（general-purpose-1）。任务：**验证第 3 次修复是否真的解决了 R2-01 / R2-02 / R2-03 与 C02 的部分隐藏场景**，确认未破坏第 1/2 轮已判定有效的项，并攻击本次新引入的机制。
未修改任何业务代码或测试代码；只写 `reviews/2026-12-05-import-carrier/critic.json` 与本文件。
探针写在仓库外 `E:/tmp/critic/`（新增 `r3_a.py`=第 2 轮 `r2_new.py` 的修正重跑、`r3_b.py`、`r3_c.py`、`r3_d.py`；复用第 1 轮 `p1`–`p6` 与第 2 轮 `r2_new.py`、`r2_shift.py`）。

环境：`C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe` 3.12.10，psd_tools 1.27.0，cwd=`src/plugin-service`，探针以 `PYTHONPATH=.` 运行。

## 0. 实际执行的命令清单

| # | 命令 | 目的 |
|---|---|---|
| V1 | `git status --short` / `git diff --stat -- <三个文件>` | 变更范围（+757/-29） |
| V2 | `python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export` | 基线 |
| V3 | `python -c "inspect.getsource(PSDImage.descendants / Group.descendants / PSDImage.remove / PSDImage._update_record / Group.__iter__)"` | 取证：`remove` 只就地改 `_layers` 并置 `layer._parent=None`；`_update_record` 只重建 record，不重建 API 图层对象 |
| V4 | `PYTHONPATH=. python E:/tmp/critic/r3_a.py` | 第 2 轮 N1–N9 逐条重跑（修正 `descendants()` 生成器下标 bug） |
| V5 | `PYTHONPATH=. python E:/tmp/critic/r2_shift.py` | 第 2 轮 N10–N12 + 回归 R1–R5 |
| V6 | `PYTHONPATH=. python E:/tmp/critic/r3_b.py` | 新机制攻击 A–F |
| V7 | `PYTHONPATH=. python E:/tmp/critic/r3_c.py` | 新机制攻击 A2/G–M |
| V8 | `PYTHONPATH=. python E:/tmp/critic/r3_d.py` | 真实索引错位 S1–S3（承载图层被排到源图层之前/之间） |
| V9 | `PYTHONPATH=. python E:/tmp/critic/p1_roundtrip.py` `p2_layerindex.py` `p5_geometry.py` `p3_risks.py` `p4_trigger.py` `p6_downscale.py` | 第 1 轮回归 |
| V10 | `python -c "..."`（CMYK 载体通道取证） | `len(car._record.channel_info)=5`、`car.numpy().shape=(42,42,5) max=0`、`topil().getbands()=('C','M','Y','K')`、`_is_blank_carrier=False` |

## 1. 基线

```
Ran 61 tests in 62.248s
OK
```
（第 2 轮为 58 个；本次新增 3 个用例，全绿。）

## 2. 四条待验证项的结论

| 项 | 结论 | 关键证据 |
|---|---|---|
| **R2-01** 首次导出误删用户图层 | **部分有效，仍 open** | 通过：`r3_a.py` N1 导出后 `[(0,'front'),(1,'guide · 路径'),(2,'front · L0 · 路径')]`，用户图层保留且 `pixels preserved? True`；N1b 该层就是裁片源时 `sourceLayerIndex=1` 仍正确、源栅格存活。**未通过**：`r3_b.py` C（文档含 `Cut 001 \| panel-… \| layer 0` → `had_resources=True`）用户空白矢量蒙版图层 `my own guide · 路径` 被删；`r3_b.py` D（首次导出）用户图层名 `user · L3 · 路径` 被删。见 **R3-03**。 |
| **R2-02** 索引标签指向错误源图层 | **有效 → fixed** | `r2_shift.py` N10：导出后 `[(0,'guide · 路径'),(1,'front'),(2,'back'),(3,'front · L1 · 路径')]`、`carriers={3:('front',1)}`、`regions=[('front',1,'vector')]`，`layer at that index is: ['front']`（第 2 轮为错误的 `['back']`）。N11 两片 `front->1 / back->2` 正确。N12 再导出一轮 layers/carriers/regions 完全一致，无 L 标签嵌套。`r3_b.py` B/B2（源图层在组内）`layer at each region index = ['front','back','side']`。`r3_d.py` S3（组源图层 + 载体在组后）round1/round2 均 2 条、索引正确。`r3_c.py` A2：`survivors keep identity: True`（含嵌套 `remove` 之后），`id()` 映射可靠。 |
| **R2-03** 组源图层导致整篇机制关闭 | **部分有效，仍 open** | 机制不再关闭：`p5_geometry.py` 第 14 项 `carriers={2:('grp',0)}`、`regions=[('grp',0,'vector')]`（第 2 轮为 `{}`）；`r3_c.py` I `carriers={2:('nest',0),3:('legacy-piece',1)}`，名称不再带后缀、layer_index 指向源图层。**但重复未消除**：I 的 regions 为 **3 条（期望 2）**，`legacy-piece` 出现两次（组自身矢量蒙版 + 其承载图层）；`r3_c.py` J 再导出一轮变 **4 条**，承载图层名退化为两个 `legacy-piece · L1 · 路径`。根因：read_regions（psd_import.py:453-525）对任何有 paths 的可见图层都产出 region，承载机制只压制 alpha 兜底，不压制源图层自带的矢量蒙版。 |
| **C02** 部分隐藏仍静默丢片 | **未修好，仍 open（失败形态改变）** | 全部隐藏仍有效：`p3_risks` 4C `regions=[('front',0,'alpha')]`、4D `regions=[('panel',0,'alpha')]`；`p6_downscale` 第 16 项不再空。**部分隐藏**：`r3_b.py` E（3 源 3 载体，隐藏 back）regions 变 **5 条**（期望 3）：`[('front',0,'alpha'),('back',1,'alpha'),('side',2,'alpha'),('front · L0 · 路径',3,'vector'),('side · L2 · 路径',5,'vector')]`，`auto_count=3 skipped=[]`、warnings 只有描边提示。`r3_a.py` N2（合并布局）`[('panel',0,'alpha'),('p0 · L0 · 路径',2,'vector'),('p2 · L0 · 路径',4,'vector')]` —— p1 的确认路径**仍然丢失**，被整层 alpha 的 `panel` 顶替。见 **R3-02**。 |

## 3. 是否破坏第 1/2 轮已判定有效的项 —— 未破坏

| 项 | 结果 |
|---|---|
| C01 往返不翻倍 | `p1_roundtrip` 1A round2 1 条、1B round2 3 条且几何一致；`p6_downscale` 第 15 项 `duplicate regions on round 2: False`；`r2_shift` R5（19 片 / 6000x4000 缩放）round1=19 indices=[0]、round2=19 indices=[0] names_unique=True；`r3_a` N5 连续 4 轮恒 3 条、groups 恒 1 |
| C03 索引指向源图层 | `p2_layerindex` 2C 索引 0 指向 `renamed-source`；2D 19 片全 layer_index=0；`r3_b` B/B2 一致 |
| C04 外来图层不抑制 alpha | `p4_trigger` 3A-redo `carriers={}`、`regions` 3 条、`auto_count=2`；`p3_risks` 3A 同 |
| C05 同名裁片配对 | `p2_layerindex` 2F `{2:('panel',0),3:('panel',1)}`、x=10.0/100.0；`p5_geometry` 第 11 项交换槽位不变；`r3_a` N4b 旧命名同样正确 |
| C06 名称截断 | `p5_geometry` 第 13 项 len=249/250/251/254/255 全 `carriers=1 regions=1 auto=0`；`p2` 2G 260 字符 1 条；`r3_a` N9 len=240…300 `tag_ok=True` |
| C07 首尾空格 | `p5_geometry` 第 12 项 `carriers={1:('panel ',0)}`、`regions=[("'panel '",0,'vector')]` |
| C08 测试基线 | 61 tests OK |
| C09 topil 异常 | `r3_a` N6：承载图层 `topil()` 抛 `RuntimeError('boom')` → 仍 `{1:('panel',0)}`、regions 1 条 vector、`auto_count=0`；`p4_trigger` 第 8 项一致 |
| C10 docstring | psd_export.py:104-127 只描述命名格式；判定条件集中在 psd_import.py:366-432 |
| CMYK / 灰度零像素变化 | `r2_shift` R1：`CMYK changed_px=0`、`GRAYSCALE changed_px=0`、承载图层 `alpha_max=0.0`、regions 均为 `[('panel',0,'vector')]` |
| 内存峰值 / 性能 | `r2_shift` R2：导出峰值 146.9 MB、导入峰值 179.0 MB、`read_regions` 0.46s、regions=6；`p3_risks` 第 8 项 `_path_carriers` 0.014s、`read_regions` 0.48s |
| DH1036 五片同层 | `r2_shift` R3：5 条 region 全 `layer_index=0`，`read_piece_paths` 5/5 命中 |
| legacy 矢量蒙版读回 | `r2_shift` R4：`regions=[('front',0,'vector')]`、`read_piece_paths` 1 条；`p3_risks` 6a/6b/6c 与第 1/2 轮一致 |
| 索引稳定性（对象身份级） | `p3_risks` 第 5 项 `identical across two calls: True` / `identical after topil(): True`；`p4_trigger` 5-redo `STABLE: True`；`r3_c` A2 含 `remove()` 后仍稳定 |
| 循环导入 | `p4_trigger` 第 7 项两顺序子进程均 rc=0 |
| 几何精度（缩放/非缩放） | `p5_geometry` 第 10 项 doc 600x800 → (20,30)-(120,180)；`p6_downscale` 第 15 项缩放后仍精确 (100,100),(500,100),(500,900),(100,900) |

## 4. 本次修复引入的新缺陷（2 条 P1 + 1 条 P2 + 1 条 advisory）

### CVM-006-R3-01（P1）`_is_blank_carrier` 假阴性 → 上一轮承载图层不被清理 → 裁片逐轮翻倍

`psd_export.py:145` 的 `if raster is None or 'A' not in raster.getbands(): return False`。CMYK 承载图层的 `topil()` 只有 `('C','M','Y','K')`，于是判空失败，`_drop_previous_export` 不删自己上一轮写出的载体。

```
r3_c.py L（CMYK 单片）
  round1 layers: [(0,'panel'),(1,'panel · L0 · 路径')]   regions 1 条
  round2 layers: [(0,'panel'),(1,'panel · L0 · 路径'),(2,'panel · L0 · 路径')]
  round2 carriers: {1:('panel',0), 2:('panel',0)}
  round2 regions: [('panel',0,'vector'),('panel',0,'vector')]
  region paths identical (true duplicate)? True
  round3 layers: 6 个   round3 region count: 4

r3_c.py M（CMYK 合并布局 3 片）
  round1 regions 3 条 -> round2 regions 6 条，且多出一个非空 '裁片路径' 组（R2-05 的空组清理也失效）

r3_c.py G（把载体改成不透明）
  _is_blank_carrier = False -> round2 layers 3 个承载图层，
  名称退化为 'panel · L0 · 路径 · L1 · 路径'（L 标签嵌套），regions 3 条
```

根因取证：`len(car._record.channel_info)=5`、`car.numpy().shape=(42,42,5)`、`max=0`（确实全透明），但 `topil().getbands()=('C','M','Y','K')`。RGB / GRAYSCALE 正常（`blank=True`，清理生效）。
第 1/2 轮漏掉的原因：第 2 轮的 `_drop_previous_export` 只按后缀无条件删除，不存在判空函数；第 1/2 轮的 CMYK/灰度回归（`r2_shift.py` R1）只跑了**一轮**导出，只验证像素零变化，从未验证 CMYK 文档的**再导出清理**。

### CVM-006-R3-02（P1）不可见承载图层 → 整篇关闭机制后产生重复 region，并使再导出硬失败

`psd_import.py:398-402` 的 `return {}` 不是干净回退：机制关闭后 read_regions 仍给每个**可见**承载图层自己的矢量蒙版产出 region，源图层同时重新走 alpha 描边。

```
r3_b.py E（3 源 3 载体，隐藏 back 的载体）
  baseline regions: [('front',0,'vector'),('back',1,'vector'),('side',2,'vector')]   # 3 条正确
  隐藏后 carriers: {}
  隐藏后 regions: [('front',0,'alpha'),('back',1,'alpha'),('side',2,'alpha'),
                  ('front · L0 · 路径',3,'vector'),('side · L2 · 路径',5,'vector')]   # 5 条
  auto_count=3 skipped=[] warnings=['自动描边过滤了微小透明孔洞…']

r3_a.py N2（合并布局 3 片同源，隐藏 p1）
  regions: [('panel',0,'alpha'),('p0 · L0 · 路径',2,'vector'),('p2 · L0 · 路径',4,'vector')]
  # p1 的确认路径仍然丢失，被整层 alpha 的 'panel' 顶替

r3_c.py K（把 E 的文档再导出）
  RE-EXPORT FAILED: ValueError 源图层在清理上一轮导出后不可用，请重新上传原始 PSD
  # region 的 layer_index 3/5 指向会被 _drop_previous_export 删掉的承载图层

r3_d.py S1 / S2（承载图层被排到源图层之前 / 之间）
  moved/interleaved carriers: {}   regions 4 条（期望 2）   RE-EXPORT FAILED: ValueError …
```

多余 region 的名称带 ` · L<n> · 路径` 后缀、`layer_index` 指向空白承载图层；`skipped_layers` 与 `warnings` 都不提示，调用方无法察觉。
第 1/2 轮漏掉的原因：第 2 轮 C02 只统计 region 条数（部分隐藏得 2 条、判为「静默丢片」），没有检查关闭机制后可见承载图层自身会不会变成 region；第 2 轮 R2-03 的 N7 虽已出现 4 条 region，但被归因于 all-or-nothing 分支，未被识别为 read_regions 的结构性缺口。

### CVM-006-R3-03（P2）R2-01 只被收窄、未关闭：`had_resources` 或 L 标签仍会删用户图层

```
r3_b.py C（文档含 Cut 001 | panel-… | layer 0）
  before: [(0,'panel'),(1,'my own guide · 路径')]     # 空白 + 矢量蒙版
  after : [(0,'panel'),(1,'panel · L0 · 路径')]
  >>> user layer "my own guide · 路径" survived? False

r3_b.py D（首次导出，had_resources=False）
  before: [(0,'panel'),(1,'user · L3 · 路径')]        # 空白 + 矢量蒙版
  after : [(0,'panel'),(1,'panel · L0 · 路径')]
  >>> user layer "user · L3 · 路径" survived? False
```

`had_resources` 只能证明「文档曾经被我们导出过」，不能证明某个具体图层是我们写的。
第 1/2 轮漏掉的原因：第 2 轮 N1 与新增测试 `test_first_export_keeps_a_foreign_path_layer` 都只用了「不透明、无矢量蒙版、无 Cut 资源、无 L 标签」的用户图层，恰好落在新判定的安全区。

### CVM-006-R3-04（P3 advisory）新增测试的断言强度不足以发现 R3-01/02/03

`tests/test_psd_source_export.py:235` 的 `self.assertTrue(res['regions'] or res['skipped_layers'], …)` 在 `r3_b.py` E 的 5 条重复 region 下依然通过；`:254-270` 的外来图层用例只覆盖 `had_resources=False` 且名字不带 L 标签；无 CMYK 再导出清理用例。61 tests 全绿的同时 R3-01/02/03 均存在。

## 5. 观察到但**非本次引入**（不开新战场）

- `r3_a.py` N4c 混合命名 ordinal 错位：`{2:('panel',0),3:('panel',0)}`，期望 `{0,1}` —— 与第 2 轮一致，属既有 R2-04 advisory。
- `r3_c.py` H：旧命名承载图层名以 ` · L7` 结尾时被 `parse_carrier_name` 误读为索引 7 → `carriers={}`、regions 2 条（期望 1 条）。`parse_carrier_name` 本轮未改动，属既有限制。
- `r3_a.py` N9 长名截断：len=246/250/255/300 `name_preserved=False` —— 与第 2 轮一致，属既有 R2-06 advisory。

## 6. 结论

- **R2-02 有效（fixed）**；**R2-01 部分有效（open）**；**R2-03 部分有效（open）**；**C02 部分隐藏仍未修好（open，失败形态从「静默丢片」变为「重复 region + 内容顶替 + 再导出硬失败」）**。
- 第 1/2 轮已判定有效的项**全部未被破坏**（见 §3）。
- 本次修复新引入 2 条 P1（R3-01 判空假阴性致逐轮翻倍、R3-02 隐藏载体回退产生重复）、1 条 P2（R3-03 仍会删用户图层）、1 条 advisory（R3-04 测试断言过弱）。
- 状态分布（共 20 条）：fixed × 11，open × 6（C02、R2-01、R2-03、R3-01、R3-02、R3-03），advisory × 3（R2-04、R2-06、R3-04）。
  未解决项严重级：P1 × 5（C02、R2-01、R2-03、R3-01、R3-02），P2 × 1（R3-03），P3 × 3（advisory）。P0 × 0。
- 三条 P1 的共同根因：`_is_blank_carrier` 用 `topil()` 波段判空（CMYK 无 alpha 波段），以及「关闭承载机制」时 read_regions 没有跳过承载图层自身的矢量蒙版。
- `critic.json` 已写回 `status` / `round3` 字段并追加 4 条新 finding；status 取值均在 `contracts/review-findings.schema.json` 允许集合内（open / fixed / advisory）。
