# Critic notes — 2026-12-05-import-carrier

评审对象：CVM-006 导入侧承载图层复用（`_path_carriers` + `read_regions` 禁用 alpha 回退）。
角色：独立攻击者。未修改任何业务代码或测试代码。探针脚本写在 `E:/tmp/critic/`（仓库外临时目录）。

环境：`C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe` 3.12.10，psd_tools 1.27.0，cwd=`src/plugin-service`，
探针统一以 `PYTHONPATH=E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service` 运行。

## 0. 基线复现（不采信结论）

```
cd src/plugin-service && python -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples \
  tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export
→ Ran 54 tests in 65.474s / OK
```

与任务给出的结论一致。54 个测试全绿，但下面 10 条缺陷全部未被这 54 个测试覆盖。

## 1. 实际执行的验证命令清单

| # | 命令 | 覆盖维度 |
|---|---|---|
| V1 | `git status --short` / `git diff -- <三个文件>` | 变更范围确认 |
| V2 | `python -m unittest tests.test_psd ... test_psd_source_export` | 基线 |
| V3 | `python -c "import psd_tools; print(psd_tools.__version__)"` + `inspect.getsource` 读 `Layer.is_visible` / `Layer.name` | 依赖行为取证 |
| V4 | `python E:/tmp/critic/p1_roundtrip.py` | 维度 1 往返（单片 + 合并布局） |
| V5 | `python E:/tmp/critic/p2_layerindex.py` | 维度 2 layer_index 全部 6 个场景 |
| V6 | `python E:/tmp/critic/p3_risks.py` | 维度 3 误判、4 漏裁片、5 索引稳定性、6 向后兼容、8 性能 |
| V7 | `python E:/tmp/critic/p4_trigger.py` | 维度 3 精确触发条件、5 对象级稳定性、7 循环导入、8 异常路径、smartobject |
| V8 | `python E:/tmp/critic/p5_geometry.py` | 维度 1 几何（缩放）、资源顺序依赖、空白名、截断边界、组源图层 |
| V9 | `python E:/tmp/critic/p6_downscale.py` | 维度 1 大文档缩放往返、维度 4 静默空结果 |
| V10 | `python -c "<schema 校验>"` | critic.json 对 contracts/review-findings.schema.json 校验 → schema-ok: True |

## 2. 逐维度结论与关键输出

### 维度 1 往返正确性 —— 不通过（C01）
`p1_roundtrip.py` PROBE 1A（单片）：
```
regions: [('panel', 0, 'vector')]
round2 layers: [(0,'panel'),(1,'panel · 路径'),(2,'panel · 路径')]
round2 regions: [('panel',0,'vector'), ('panel',0,'vector')]
round2 carriers: {1: ('panel',0), 2: ('panel',0)}
```
PROBE 1B（合并 3 片）：round2 regions 由 3 条变 6 条，几何两两完全相同。
`p6_downscale.py` 第 15 项（6000x4000 → work 4096x2730）：`ROUND2 regions: [('z0',0,'vector'),('z0',0,'vector')]`，`duplicate regions on round 2: True`。
几何本身正确：缩放后仍精确为 (100,100),(500,100),(500,900),(100,900)；`p5_geometry.py` 第 10 项 600x800 文档返回文档像素坐标 (20,30)-(120,180)，与 `work_size` 一致，**几何与尺寸链路无缺陷**。

`server.py:317` 证实再导出用的就是用户重新上传的 PSD（`/api/psd/import` 把它存成新 source），所以「导出→导入→再导出」是真实用户路径，不是构造场景。

### 维度 2 layer_index 映射 —— 不通过（C03 / C05 / C07）
`p2_layerindex.py`：
- 2A 资源名可解析：`carriers={1:('panel',0)}` ✓
- 2B 资源名不可解析但有同名源图层：`carriers={1:('panel',0)}` ✓
- 2C 资源名不可解析且无同名源图层：`carriers={1:('panel',1)}` → **layer_index=1 指向 'panel · 路径' 自身** ✗
- 2D 槽位耗尽（19 片）：资源 18 个，`carriers` 第 19 项 `20:('p18',20)` → **p18 指向自身承载图层** ✗
- 2E 多承载图层共享同一源图层（不同名）：`{2:('a',0),3:('b',0)}` ✓
- 2F 同名裁片来自不同源图层：`carriers={2:('panel',0),3:('panel',0)}`，**期望 {0,1}** ✗
- 2G 承载图层名超长被截断：`carriers={}`，regions 2 条（alpha + vector）✗

`p5_geometry.py` 第 11 项进一步证明 2F 的错误映射还依赖资源迭代顺序：交换 2000/2001 槽位后 `carriers` 变成 `{2:('panel',1),3:('panel',1)}`。
第 12 项：裁片名 `'panel '`（尾随空格）→ `carriers={1:('panel',1)}`，layer_index 指向承载图层。
第 14 项：源图层是组时靠资源命中，索引正确（`by_name` 排除组，仅在资源耗尽时才会退化）。

### 维度 3 误判风险 —— 可触发，后果严重（C04）
首次尝试（`p3_risks.py` 3A）用 `create_pixel_layer(RGBA)` 建全透明层，`carriers={}`——因为 RGB 文档上 `create_pixel_layer` 会丢掉 alpha，`topil()` 无 `'A'` 波段。**因此误判的精确触发条件是「带 alpha 通道且 alpha 全 0」**。

改用 `create_pixel_layer_from_array(planes+1)` 复现（`p4_trigger.py` 3A-redo）：
```
layers: [(0,'front','pixel',True),(1,'back','pixel',True),(2,'guide · 路径','pixel',True)]
carriers: {2: ('guide', 2)}
regions: [('guide', 2, 'vector')]
auto_count=0 skipped=[] warnings=[]
>>> CONTROL (no helper) gives 2 alpha regions. Got 1 regions, auto=0
```
后果：两个真实纸样层 front/back 的 region 全部消失，只剩一个 bogus region，且 `skipped_layers` 与 `warnings` 全空——**静默丢片**。对照组 3B：`regions=[('front',0,'alpha'),('back',1,'alpha')], auto_count=2`。

### 维度 4 漏裁片风险 —— 不通过（C02）
- 4A 只导出 2 层中的 1 层：隐藏层本来就被 `read_regions` 第 428 行跳过，**非回归**。
- 4B 合并拼版只导出部分岛：2 条 carrier region，未导出岛不可达——行为变化但符合导出侧「omitted pieces remain recoverable but hidden」的设计，记为设计取舍，不单列 finding。
- **4C 隐藏承载图层**：`carriers(忽略可见性)={1:('front',0)}`，`regions=[]`，`auto_count=0`，`skipped=[]` ✗
- **4D 隐藏『裁片路径』组**：`carriers={2,3,4}`，`regions=[]` ✗（3 片全丢）
- `p6_downscale.py` 第 16 项确认返回体：`regions=[] auto_count=0 skipped_layers=[]`，warnings 只有尺寸提示——调用方完全无法察觉。
- smartobject 分支（`p4_trigger.py` 第 9 项）：承载图层存在时源 smartobject 层不再被描边，只出 carrier region，符合设计意图；但与 C02 叠加后就是 0 region。

### 维度 5 索引稳定性 —— 通过（无 finding）
`p4_trigger.py` 第 5 项（对象级取证）：
```
same length: True 5
same object identity per index: True
same names per index: True
STABLE: True
```
`p3_risks.py` 第 5 项补充：`identical across two calls: True`，`identical after topil(): True`。
`_path_carriers` 内的 `list(psd.descendants())` 与 `read_regions` 主循环的 `enumerate(psd.descendants())` 顺序、对象身份均一致，且 `topil()` 不改变顺序。

### 维度 6 向后兼容 —— 通过（无 finding）
`p3_risks.py` 第 6 项：
- 6a 仅图层矢量蒙版（旧 annotate 产物）：`regions=[('front',0,'vector')]` ✓
- 6b 仅 alpha：`regions=[('front',0,'alpha')], auto_count=1` ✓
- 6c `build_psd` 产物：`regions=[('cut1',4,'vector')]` ✓
无承载图层的旧文件行为完全不变。

### 维度 7 循环导入 —— 通过（无 finding）
`p4_trigger.py` 第 7 项（独立子进程，两种顺序）：
```
import app.psd_import        rc=0 out='OK import app.psd_import' err=''
import app.psd_export        rc=0 out='OK import app.psd_export' err=''
```
`psd_import` 顶层 `from app.psd_export import CARRIER_SUFFIX` 与 `psd_export.annotate_psd` 内 `from app.psd_import import open_psd` 不构成循环失败。

### 维度 8 其他
- **异常路径**：`p4_trigger.py` 8a，无路径资源的 PSD（`ImageResources len=1`）→ `carriers={}`，正常。8b，`topil()` 抛异常被 `except Exception` 吞掉 → 承载图层不被识别 → alpha 回退重新启用 → 重复 region 风险（C09）。
- **性能**：`p3_risks.py` 第 8 项，6000x4000 文档、6 个承载图层：`_path_carriers` 0.017s，`read_regions` 全程 0.44s。开销可忽略，**无 finding**。
- **可测试性**：`tests/test_psd_source_export.py:245` 的槽位耗尽测试只断言 `read_piece_paths`，未断言 `read_regions` 的 layer_index（C08）。

## 3. 严重级分布

P0 × 0，P1 × 5，P2 × 3，P3 × 2，合计 10 条。status：open × 9，advisory × 1。

未发现 P0：所有缺陷都需要特定输入或特定用户操作触发，没有无条件的数据损坏或服务不可用。

## 4. 我验证过但未发现问题的维度（避免「找不到缺陷」含糊）

维度 5 索引稳定性（对象身份级）、维度 6 向后兼容（三种旧文件形态）、维度 7 循环导入（两顺序子进程）、
维度 8 性能（6000x4000 实测）、往返几何精度（缩放与非缩放两种）、`image_resources` 缺失的异常路径。
