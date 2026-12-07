# Critic round 2 — 2026-12-05-import-carrier

角色：第 2 轮独立攻击者（general-purpose-1）。任务：**验证第 1 轮 10 条 findings 的修复是否真的有效**，并攻击本次修复新引入的机制。
未修改任何业务代码或测试代码；只写 `reviews/2026-12-05-import-carrier/critic.json` 与本文件。
探针写在仓库外 `E:/tmp/critic/`（新增 `r2_new.py`、`r2_shift.py`，复用第 1 轮 `p1`–`p6`）。

环境：`C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe` 3.12.10，psd_tools 1.27.0，
cwd=`src/plugin-service`，探针以 `PYTHONPATH=.` 运行。

## 0. 实际执行的命令清单

| # | 命令 | 目的 |
|---|---|---|
| V1 | `git status --short` / `git diff --stat -- <三个文件>` | 变更范围（+659/-28） |
| V2 | `python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export` | 基线 |
| V3 | `python -c "inspect.getsource(Layer.is_visible / PSDImage.remove / Group.remove / create_pixel_layer_from_array / create_group)"` | 依赖行为取证：`remove` 存在且会 `layer._parent=None`；`is_visible()` 递归父级 |
| V4 | `PYTHONPATH=. python E:/tmp/critic/p1_roundtrip.py` | C01 |
| V5 | `PYTHONPATH=. python E:/tmp/critic/p2_layerindex.py` | C03 / C05 / C06 |
| V6 | `PYTHONPATH=. python E:/tmp/critic/p3_risks.py` | C02 / C04 / 回归（索引稳定性、向后兼容、性能） |
| V7 | `PYTHONPATH=. python E:/tmp/critic/p4_trigger.py` | C04 / C09 / 循环导入 / smartobject |
| V8 | `PYTHONPATH=. python E:/tmp/critic/p5_geometry.py` | C05 顺序依赖 / C06 边界 / C07 |
| V9 | `PYTHONPATH=. python E:/tmp/critic/p6_downscale.py` | C01 大文档缩放 / C02 静默空结果 |
| V10 | `PYTHONPATH=. python E:/tmp/critic/r2_new.py` | 新机制攻击 N1–N9 |
| V11 | `PYTHONPATH=. python E:/tmp/critic/r2_shift.py` | 索引错位 N10–N12 + 回归 R1–R5 |

## 1. 基线

```
Ran 58 tests in 62.362s
OK
```
（第 1 轮为 54 个；新增 4 个用例，全绿。）

## 2. C01–C10 逐条验证结论

| ID | 结论 | 关键证据 |
|---|---|---|
| C01 往返翻倍 | **有效** | p1 1A round2 regions 1 条；1B round2 regions 3 条且几何与 round1 一致；p6 #15 `duplicate regions on round 2: False`；r2_shift R5（19 片 / 6000x4000 缩放）round2 regions=19、indices=[0]、names_unique=True；r2_new N5 连续 4 轮恒为 3 条 |
| C02 静默丢片 | **部分有效，仍 open** | 全部隐藏已修：p3 4C `carriers={}` → `regions=[('front',0,'alpha')]`；4D `regions=[('panel',0,'alpha')]`；p6 #16 不再返回空 regions。**部分隐藏仍静默丢片**：r2_new N2（3 片隐藏 p1）`carriers={2:('p0',0),4:('p2',0)}`、`regions=[('p0',0,'vector'),('p2',0,'vector')]`、`auto_count=0 skipped=[] warnings=[]` |
| C03 layer_index 退化 | **有效** | p2 2C `carriers={1:('panel',0)}`、索引 0 指向 `renamed-source`（非承载图层）；2D 19 片全部 layer_index=0；r2_shift R5 一致。（同症状经新路径复现，见 R2-01/02/03） |
| C04 误判 | **有效** | p4 3A-redo `carriers={}`、`regions=[('front',0,'alpha'),('back',1,'alpha'),('guide · 路径',2,'vector')]`、`auto_count=2`；p3 3A 同 |
| C05 同名裁片 | **有效** | p2 2F `carriers={2:('panel',0),3:('panel',1)}`、x=10.0/100.0；p5 #11 交换槽位后结果不变；r2_new N4b 旧命名 ordinal 配对同样正确 |
| C06 名称截断 | **有效** | p5 #13 len=249/250/251/254/255 全部 `carriers=1 regions=1 auto=0`；p2 2G 260 字符 1 条 vector；r2_new N9 len=240…300 `tag_ok=True` 全部（` · L0` 与 ` · 路径` 均完整） |
| C07 strip 不一致 | **有效** | p5 #12 `carriers={1:('panel ',0)}`、`regions=[("'panel '",0,'vector')]`，layer_index=0 指向源图层 |
| C08 测试缺口 | **有效** | 新增 `test_slot_exhausted_export_reimports_with_source_layer_index`（tests/test_psd_source_export.py:210-222）对 read_regions 断言 19 条 / `{layer_index}=={0}` / 全 vector；58 tests OK |
| C09 topil 异常 | **有效** | r2_new N6：真实导出上把 PixelLayer.topil 换成对承载图层抛 `RuntimeError('boom')` → `_path_carriers` 仍 `{1:('panel',0)}`、regions 1 条 vector、auto_count=0，无重复 |
| C10 docstring | **有效** | psd_export.py:104-110 不再声明识别规则，只描述命名格式；判定条件集中在 psd_import.py:365-377 |

## 3. 是否破坏此前验证有效的项 —— 未破坏

| 项 | 结果 |
|---|---|
| CMYK / 灰度零像素变化 | r2_shift R1：`CMYK changed_px=0`、`GRAYSCALE changed_px=0`，承载图层 `alpha_max=0.0`，regions 均为 `[('panel',0,'vector')]` |
| 内存峰值 / 性能 | r2_shift R2（6000x4000、6 承载图层）：导出峰值 146.9 MB、导入峰值 179.0 MB、`read_regions` 0.48s、regions=6。p3 #8：`_path_carriers` 0.013s（1 轮 0.017s）、`read_regions` 0.42s（1 轮 0.44s），无退化 |
| 同名源图层读回 | p2 2F + `test_same_named_source_layers_read_back_by_index` 通过 |
| DH1036 五片同层 | r2_shift R3：5 条 region 全部 `layer_index=0`，`read_piece_paths` 5/5 命中 |
| legacy 图层矢量蒙版读回 | r2_shift R4：`regions=[('front',0,'vector')]`、`read_piece_paths` 返回 1 条；p3 6a/6b/6c 三种旧文件形态结果与第 1 轮完全一致 |
| 索引稳定性（对象身份级） | p3 #5 `identical across two calls: True` / `identical after topil(): True`；p4 #5-redo `STABLE: True` |
| 循环导入 | p4 #7 两顺序子进程均 rc=0 |
| 几何精度（缩放/非缩放） | p5 #10 doc 600x800 → (20,30)-(120,180)；p6 #15 缩放后仍精确 (100,100),(500,100),(500,900),(100,900) |

## 4. 本次修复引入的新缺陷（3 条 P1 + 3 条 advisory）

### CVM-006-R2-01（P1）`_drop_previous_export` 无条件删除用户的 `· 路径` 图层
`psd_export.py:151` 的 `layers=[l for l in psd.descendants() if not l.is_group() and name.endswith(CARRIER_SUFFIX)]` 不做任何"是否本模块写出"的判定，且 `annotate_psd:322` 在**每一次**导出（含首次）都调用它。

```
r2_new.py N1
  source layers:   [(0,'front'),(1,'guide · 路径')]
  exported layers: [(0,'front'),(1,'front · L0 · 路径')]
  >>> user layer "guide · 路径" still present? False

r2_new.py N1b（该层就是裁片源，sourceLayerIndex=1）
  exported layers: [(0,'front'),(1,'guide · L1 · 路径')]
  regions: [('front',0,'alpha'),('guide · L1 · 路径',1,'vector')]
  >>> source raster of the piece survived? False
```
与 C04 的修复自相矛盾：导入侧已承认"用户的 `· 路径` 图层不是我们的"，导出侧却把它删掉。`server.py:317` 证实导出作用于用户上传的原始 PSD。
第 1 轮漏掉的原因：`_drop_previous_export` 在第 1 轮代码中不存在。

### CVM-006-R2-02（P1）删除图层导致 L<索引> 错位
`psd_export.py:319` 按**删除前**的 descendants 取 `layers`，`:322` 才删除，`:340/:352` 把删除前的索引写进承载图层名与资源。

```
r2_shift.py N10（源 [guide · 路径, front, back]，导出 front=1）
  exported layers: [(0,'front'),(1,'back'),(2,'front · L1 · 路径')]
  carriers: {2: ('front', 1)}
  regions: [('front', 1, 'vector')]
  >>> layer at index 1 is: ['back']        # 静默指向错误源图层，psd_import.py:424 校验全部通过

r2_shift.py N11（2 片）
  carriers: {}
  regions: [('front',0,'alpha'),('back',1,'alpha'),('front · L1 · 路径',2,'vector'),('back · L2 · 路径',3,'vector')]

r2_shift.py N12（把 N11 产物再导出一轮）
  round2 layers: 6 个，regions: 6 条（2 片）
  承载图层名退化为 'front · L1 · 路径 · L2 · 路径'（L 标签嵌套），错误逐轮放大
```
第 1 轮漏掉的原因：第 1 轮没有 `_drop_previous_export`，删除不会发生，索引天然对齐。

### CVM-006-R2-03（P1）组源图层触发 all-or-nothing，整篇机制关闭
`psd_import.py:424` 的 `if layers[source].is_group() or source in carrier_indexes: return {}`。
上一版（git HEAD）的 `annotate_psd` 合并分支把矢量蒙版写在**组**上，这类已交付文件再导入→再导出即命中。

```
r2_new.py N7
  legacy doc regions: [('nest',0,'alpha'),('legacy-piece',1,'vector')]   # layer 1 是组
  re-exported layers: [(0,'nest'),(1,'legacy-piece'G),(2,'nest · L0 · 路径'),(3,'legacy-piece · L1 · 路径')]
  carriers: {}
  regions after re-export: [('nest',0,'alpha'),('legacy-piece',1,'vector'),
                            ('nest · L0 · 路径',2,'vector'),('legacy-piece · L1 · 路径',3,'vector')]
```
2 片变 4 片，后两条 region 名字带后缀且 layer_index 指向空白承载图层。第 1 轮 `p5_geometry.py` 第 14 项已验证"源图层是组时靠资源命中，索引正确"，故为本次引入的回归。

### CVM-006-R2-04（P3 advisory）L 标签与旧命名混用时 ordinal 计数器错位
`psd_import.py:419` 的 `used[slug]` 只在走资源分支时递增。r2_new N4c：layers `[(0,'panel'),(1,'panel'),(2,'panel · L0 · 路径'),(3,'panel · 路径')]` → `carriers={2:('panel',0),3:('panel',0)}`，期望 `{0,1}`。纯旧命名（N4b）与纯新命名（p2 2F）均正确。需在 Photoshop 手工改掉 L 标签才触发。

### CVM-006-R2-05（P3 advisory）空『裁片路径』组逐轮累积
`_drop_previous_export` 只删承载图层不删空组。r2_new N5：round2 groups=2、round3 groups=3、round4 groups=4（regions 恒为 3 条，功能未破坏）。

### CVM-006-R2-06（P3 advisory）长裁片名被静默截断到 245 字符
`psd_export.py:113`。r2_new N9：len=240/244/245 `name_preserved=True`；len=246/250/255/300 `name_preserved=False`。不影响识别与几何。

## 5. 结论

- C01、C03、C04、C05、C06、C07、C08、C09、C10 **修复有效**；C02 **部分有效**（全部隐藏已修，部分隐藏仍静默丢片，保持 open）。
- 此前验证有效的项（CMYK/灰度零像素、内存峰值、同名源图层读回、DH1036 五片同层、legacy 矢量蒙版读回、索引稳定性、循环导入、几何精度）**均未被破坏**。
- 本次修复新引入 3 条 P1：R2-01（删用户图层）、R2-02（索引错位）、R2-03（组源图层致整篇机制关闭）。三者同源：`_drop_previous_export` 的删除范围过宽，且 `annotate_psd` 用删除前的索引写 L 标签；`psd_import.py:424` 的 all-or-nothing 把单条不可解析放大成整篇失效。
- 状态分布（共 16 条）：fixed × 9，open × 4（C02 + R2-01/02/03），advisory × 3（R2-04/05/06）。
  未解决项严重级：P1 × 4（C02、R2-01、R2-02、R2-03），P3 × 3（advisory）。P0 × 0。
- `critic.json` 已按 `contracts/review-findings.schema.json` 校验（required 字段齐备、status 取值合法；本机未装 jsonschema，做的是等价手工校验）。
