# Critic round 4 — 2026-12-05-import-carrier

角色：第 4 轮独立攻击者（general-purpose-1）。任务：验证「导出侧不删图层 + 导入侧去重/抑制」这套**新策略**是否真的有效。
未修改任何业务代码或测试代码；只写 `reviews/2026-12-05-import-carrier/critic.json` 与本文件。
探针写在仓库外 `E:/tmp/critic/`（新增 `r4_b.py`/`r4_c.py`/`r4_d.py` = 第 3 轮探针适配 `_carrier_is_transparent` 后的重跑，`r4_new.py`、`r4_new2.py` 为本轮新攻击；复用第 1 轮 `p1`–`p6`、第 2 轮 `r2_shift.py`、第 3 轮 `r3_a.py`）。

环境：`C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe` 3.12.10，psd_tools 1.27.0，cwd=`src/plugin-service`，探针以 `PYTHONPATH=.` 运行。

## 0. 实际执行的命令清单

| # | 命令 | 目的 |
|---|---|---|
| V1 | `git status --short` / `git diff --stat -- <三个文件>` | 变更范围（+745/-30） |
| V2 | `python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export` | 基线 |
| V3 | `git diff -- src/plugin-service/app/psd_import.py` / `psd_export.py` / `tests/test_psd_source_export.py` | 逐行审读新策略 |
| V4 | `PYTHONPATH=. python E:/tmp/critic/r3_a.py` | 第 2 轮 N1–N9 逐条重跑 |
| V5 | `PYTHONPATH=. python E:/tmp/critic/r2_shift.py` | N10–N12 + 回归 R1–R5 |
| V6 | `PYTHONPATH=. python E:/tmp/critic/r4_b.py` | A–J（含 C/D/E/F/G/H/I/J） |
| V7 | `PYTHONPATH=. python E:/tmp/critic/r4_c.py` | A2/G/H/I/J/K/L/M |
| V8 | `PYTHONPATH=. python E:/tmp/critic/r4_d.py` | 真实索引错位 S1–S3 |
| V9 | `PYTHONPATH=. python E:/tmp/critic/r4_new.py` | **本轮新攻击 T1–T10** |
| V10 | `PYTHONPATH=. python E:/tmp/critic/r4_new2.py` | **本轮新攻击 U1–U5** |
| V11 | `PYTHONPATH=. python E:/tmp/critic/p1_roundtrip.py` `p2_layerindex.py` `p5_geometry.py` `p6_downscale.py` `p3_risks.py` `p4_trigger.py` | 第 1 轮回归 |
| V12 | `python E:/tmp/critic/r4_write.py` + schema 校验 | 写回 status / round4 / 5 条新 finding |

## 1. 基线

```
Ran 61 tests in 64.911s
OK
```

## 2. 七条待验证项的结论

| 项 | 结论 | 关键证据 |
|---|---|---|
| **R2-01** 首次导出误删用户图层 | **有效 → fixed** | 导出侧不再删任何图层（`psd_export.py:138-152` 只删本模块写出的路径资源）。`r4_b.py` C（`had_resources=True`）：`before [(0,'panel'),(1,'my own guide · 路径')]` → `after [(0,'panel'),(1,'my own guide · 路径'),(2,'panel · L0 · 路径')]`，**survived=True**；D（首次导出，用户层名 `user · L3 · 路径`）**survived=True**；`r3_a.py` N1 `pixels preserved? True`、N1b 源栅格存活。 |
| **R2-02** 索引标签指向错误源图层 | **有效 → fixed（保持）** | `r2_shift.py` N10 `carriers={3:('front',1)}`、`regions=[('front',1,'vector')]`、`layer at that index is: ['front']`；N11 两片正确；N12 再导出一轮完全一致。`r4_b.py` B/B2 组内源图层 `['front','back','side']`。`r4_d.py` S1/S2（载体排在源图层之前/之间）现在由 `psd_import.py:446` 的 `source in shaped` 干净拒绝 → 抑制全部载体 + alpha 回退，regions 2 条且索引正确（第 3 轮为 4 条 + 再导出硬失败）。 |
| **R2-03** 组源图层 | **无效 → 仍 open** | `r4_b.py` I：`carriers={2:('nest',0),3:('legacy-piece',1)}`，regions 仍 **3 条（期望 2）** `[('legacy-piece',1,'vector'),('nest',0,'vector'),('legacy-piece',1,'vector')]`；J 再导出一轮仍 3 条。根因未变：`psd_import.py:538-542` 只在命中 carriers 时改写名称/索引，源图层或组**自带的矢量蒙版**仍产出自己的 region；`not carriers`（`:479`）只关掉 alpha 兜底。 |
| **R3-01** CMYK 判空假阴性 | **有效 → fixed** | `_is_blank_carrier` 已移除，改用 `_carrier_is_transparent`（`psd_import.py:366-378`）读 `numpy()[...,-1]`。`r4_b.py` F：RGB `(42,42,4)` / CMYK `(42,42,5)` / GRAYSCALE `(42,42,2)` 三者 `transparent=True`，round2/round3 regions 均恒 1 条。`r4_c.py` L（CMYK 单片）round1/2/3 均 1 条；M（CMYK 合并 3 片）round2 仍 3 条（第 3 轮为 6 条）。`r4_new.py` T1 反向验证**无假阳性**：RGB 3 通道数组层、纯黄不透明层、CMYK 不透明层、灰度单通道层均 `transparent=False`。 |
| **R3-02** 不可见载体 | **无效 → 仍 open（只修好退化情形）** | `r4_new2.py` U1（3 源 3 载体）：隐藏**最后一个**载体 side → `regions 3 条 alpha`（正确）；隐藏 front → **5 条**；隐藏 back → **4 条**。`r4_b.py` E → 4 条 `[front/back/side alpha + ('side · L2 · 路径',5,'vector')]`。`r4_c.py` K：再导出**不再硬失败**（这点已修好），但 regions 由 4 条涨到 **8 条**，并出现载体指向载体的 `side · L2 · 路径 · L5 · 路径`（`:446` 的守卫因 shaped 不完整而失效）。根因：`psd_import.py:417` `if not l.is_visible():return {}, shaped` 提前返回，**shaped 集合不完整**。 |
| **R3-03** 仍会删用户图层 | **有效 → fixed（导出侧）** | `r4_b.py` C/D 用户图层 `survived=True`。等价风险已转移到导入侧，见 **R4-02**。 |
| **C02** 部分隐藏 | **无效 → 仍 open** | `r4_new2.py` U1（见上）；`r4_new.py` T5（合并布局隐藏中间载体 p1）→ **2 条（期望 3）**，p1 丢失、p2 以带后缀名称重复；再导出后变 4 条。全部隐藏仍有效（`p3_risks` 4C/4D、`p6_downscale` 第 16 项）。 |

## 3. 是否破坏此前判定有效的项 —— 未破坏（唯一退化已单列）

| 项 | 结果 |
|---|---|
| C01 往返不翻倍 | `p1_roundtrip` 1A round2 1 条、1B round2 3 条几何一致；`p6_downscale` 第 15 项 `duplicate=False`；`r2_shift` R5（19 片 / 6000x4000）round1=19 round2=19 names_unique=True；`r3_a` N5 连续 4 轮恒 3 条；`r4_new` T6 连续 8 轮恒 6 条；`r4_new2` U5 连续 5 轮恒 19 条 |
| C03 索引指向源图层 | `p2_layerindex` 2C/2D；`r4_b` B/B2 |
| C04 外来图层不抑制 alpha | `p3_risks` 3A / `p4_trigger` 3A-redo `auto_count=2`、front/back 两条 alpha region（外来图层自身被抑制属 R4-02） |
| C05 同名裁片配对 | `p2_layerindex` 2F `{2:('panel',0),3:('panel',1)}`、x=10.0/100.0；`p5_geometry` 第 11 项顺序无关。**legacy 无标签变体已退化 → R4-01** |
| C06 名称截断 / C07 首尾空格 | `p5_geometry` 第 13 项（len 249/250/251/254/255 全 1 条）、第 12 项 `('panel ',0)` |
| C08 测试基线 | 61 tests OK |
| C09 topil 异常 | `r3_a` N6 `carriers={1:('panel',0)}`、1 条 vector、auto=0 |
| C10 docstring | `psd_export.py:138-152` 已描述「只删路径资源、不删图层」 |
| CMYK / 灰度零像素变化 | `r2_shift` R1：`CMYK changed_px=0`、`GRAYSCALE changed_px=0`、`alpha_max=0.0` |
| 内存峰值 / 性能 | `r2_shift` R2 导出 146.9 MB、导入 179.0 MB、`read_regions` 0.49s；`r4_new2` U5（19 片 6000x4000）导入 0.65→0.72s |
| DH1036 五片同层 | `r2_shift` R3：5 条全 `layer_index=0`，`read_piece_paths` 5/5 |
| legacy 矢量蒙版读回 | `r2_shift` R4：`regions=[('front',0,'vector')]`、`read_piece_paths` 1 条 |
| 循环导入 | `r4_new2` U4：两顺序子进程均 rc=0（`psd_import` 顶层新增 `from app.psd_export import CARRIER_SUFFIX` 未造成环） |
| 几何精度 | `p5_geometry` 第 10 项 doc 600x800 → (20,30)-(120,180)；`p6_downscale` 第 15 项 (100,100),(500,100),(500,900),(100,900) |

## 4. 本次修复引入的新缺陷（2 条 P1 + 3 条 advisory）

### CVM-006-R4-01（P1）去重键忽略 ordinal → 同名裁片被静默吞掉

`psd_import.py:428` `candidates[(name,declared)]=(index,name,declared)` 用字典覆盖，键里没有路径资源的 ordinal。

```
r4_new.py T2  1 个源层 + 2 个同名 panel 裁片（x=20..60 与 x=100..140）
  exported layers: [(0,'panel'),(1,'裁片路径'),(2,'panel · L0 · 路径'),(3,'panel · L0 · 路径')]
  resources: [(2000,'Cut 001 | panel-320e00e73a | layer 0'), (2001,'Cut 002 | panel-320e00e73a | layer 0')]
  carriers: ({3: ('panel', 0)}, {2})
  regions: [('panel', 0, 'vector')]        >>> EXPECTED 2. got 1

r4_new.py T7  legacy 无标签同名载体（不同源层 0 / 1）
  layers: [(0,'panel'),(1,'panel'),(2,'panel · 路径'),(3,'panel · 路径')]
  carriers: ({3: ('panel', 0)}, {2})
  regions: [('panel', 0, 'vector')]        >>> EXPECTED layer_index 0 与 1 各一条. got 1

r3_a.py N4b  由第 3 轮的 2 条退化为 1 条
```

导出侧为它们写了两个载体图层和两条 ordinal 资源，所以这是导入侧单方面丢片，`skipped_layers`/`warnings` 均无提示。
前三轮漏掉的原因：第 3 轮用 `resource_map` 的 ordinal + `used` 计数器配对，同名裁片天然可区分；本轮改成字典覆盖后，`declared=None` 的 legacy 载体全部塌成一个键，而「带标签的同名同源层」在第 1–3 轮从未被构造过（`p2` 2F 只测了同名**不同**源层）。

### CVM-006-R4-02（P1）无法归属的载体形态图层会「毒化」整篇文档 → 确认路径全丢

`psd_import.py:432/444/446/450` 的四处 `return {}, shaped` 同时做了两件事：抑制全部载体形态图层（`:471`），又因为 `carriers` 为空而重新打开 alpha 兜底（`:479`）。

```
r4_new.py T4  合并布局 3 片 + 一个外来透明矢量蒙版图层 "my guide · 路径"
  exported layers: [(0,'nest'),(1,'my guide · 路径'),(2,'裁片路径'),(3,'p0 · L0 · 路径'),(4,'p1 · L0 · 路径'),(5,'p2 · L0 · 路径')]
  carriers: ({}, {1, 3, 4, 5})
  regions: [('nest', 0, 'alpha')]  auto_count=1 skipped=[]     >>> EXPECTED 3 vector. got 1
  control（去掉外来图层）: [('p0',0,'vector'),('p1',0,'vector'),('p2',0,'vector')]

r4_b.py C   had_resources=True + 外来 "my own guide · 路径"  -> regions=[('panel',0,'alpha')]
r4_b.py D   外来 "user · L3 · 路径"（声明索引 3 越界）        -> regions=[('panel',0,'alpha')]
r4_new2.py U3  numpy() 抛 RuntimeError -> _carrier_is_transparent=None -> 仍计入 shaped -> regions 1 条 alpha
r4_c.py H   parse_carrier_name 把 "sleeve · L7 · 路径" 误读为索引 7 -> 同样退化为 1 条 alpha
```

前三轮漏掉的原因：前三轮的 `_path_carriers` 只返回 carriers，无法解析时返回 `{}`，`read_regions` 仍会给每个可见载体图层自己的矢量蒙版产出 region —— 外来图层只会造成**多余** region（`p3_risks` 3A 的 3 条），不会丢片。本轮引入 `suppressed` 后，该分支变成「抑制全部 + 重开 alpha」，把「多余 region」升级成「确认路径丢失」。第 3 轮的 `r3_b` C/D 只检查图层是否被删除，没有检查导出结果的 regions。
另注：`psd_import.py:415` `if transparent is False:continue` 使 `None`（无法判定）默认算作载体形态，`U3` 即由此触发。

### CVM-006-R4-03（P3 advisory）承载图层逐轮无限累积

`r4_new2.py` U5（19 片 / 6000x4000）：round1 `layers=21 groups=1 bytes=73882262 import=0.65s` → round5 `layers=101 groups=5 bytes=74545334 import=0.72s`（体积 +0.9%，导入耗时持平）。`r4_new.py` T6（6 片 / 1200x900）8 轮后 `layers=57 groups=8`、regions 恒 6、内存峰值恒 17.1 MB。性能与体积可接受，但 Photoshop 侧会看到不断堆叠的空白图层与空 `裁片路径` 组。

### CVM-006-R4-04（P3 advisory）「后出现覆盖先出现」完全依赖文档顺序

`r4_new.py` T3：三轮导出后 `carriers=({3:('panel',0)},{1,2})`、`geom=[[79.99999,19.99999]]` —— 正常顺序下确实取到最新路径 (80,20)。但 `psd_import.py:426-429` 没有任何 ordinal/时间戳比较，用户在 Photoshop 里把较新的载体拖到较旧载体之前，导入就会静默取到旧路径。

### CVM-006-R4-05（P3 advisory）测试断言仍无法发现 R4-01 / R4-02

`tests/test_psd_source_export.py:230` 的 `assertTrue(res['regions'] or res['skipped_layers'], …)` 在 U1 的 5 条重复 region 下依然通过，且用例只有单载体文档；`:233-248` 的外来图层用例文档里没有任何导出产物，并把「guide 不出现在 regions 里」写成了期望。61 tests 全绿的同时 R4-01 / R4-02 均存在。

## 5. 观察到但**非本次引入**（不开新战场）

- `r4_new.py` T8：名字恰好匹配 `^Cut \d{3} \| … \| layer \d+$` 的用户路径资源会被 `_drop_previous_export` 删除（第 3 轮已如此）。
- `r4_new.py` T10：`annotate_psd` 仍会把源图层改名成裁片名（`psd_export.py:345`），用户图层名被覆盖并可能产生重复 region（第 1 轮起既有）。
- `r4_c.py` G：不透明载体（用户在其上作画）仍被当作普通图层，产出带后缀的重复 region 与 L 标签嵌套（第 3 轮已记录）。
- `r3_a.py` N9 / `p2` 2G：长名截断（R2-06）；`r4_c.py` H：`parse_carrier_name` 把以 ` · L7` 结尾的裁片名误读为索引（R2-04，本轮已并入 R4-02 的失败形态）。

## 6. 结论

- **有效（fixed）**：R2-01、R3-01、R3-03；**保持有效**：R2-02。
- **无效（仍 open）**：R2-03（组源图层自带矢量蒙版仍重复）、R3-02 与 C02 部分隐藏（只有「隐藏载体恰好是最后一个」才正确）、以及本轮新引入的 R4-01、R4-02。
- 第 1/2/3 轮已判定有效的项**未被破坏**（见 §3），唯一退化是 legacy 无标签同名载体由 2 条变 1 条（并入 R4-01）。
- 状态分布（共 25 条）：fixed × 14，open × 5，advisory × 6。未解决 P1 共 **5 条**：C02、R2-03、R3-02、R4-01、R4-02。P0 × 0。
- **是否收敛**：未收敛。导出侧「不删图层」的方向是对的，并且真正关闭了 R2-01 / R3-01 / R3-03 三条，还顺手修好了「再导出硬失败」；但导入侧的 `suppressed` + all-or-nothing 组合引入了两条新的 P1，且 R3-02 / C02 只在退化情形下正确、R2-03 完全未动。风险水平与第 3 轮相当（open P1 由 5 条变成 5 条，但构成已变），尚不可接受。
- `critic.json` 已写回 `status` / `round4` 字段并追加 5 条新 finding；status 取值均在 `contracts/review-findings.schema.json` 允许集合内，已用脚本校验必填字段与枚举。
