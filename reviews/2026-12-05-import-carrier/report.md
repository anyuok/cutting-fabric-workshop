# 对抗性评审报告 · 2026-12-05-import-carrier

- 范围：未声明
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 12 · P2 5 · P3 12

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| CVM-006-R2-01 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:151 | 本次新引入的 _drop_previous_export 无条件删除文档里**每一个**名字以 ' · 路径' 结尾的非组图层，不做任何『是否本模块写出』的判定。用户的自有图层只要名字碰巧以该后缀结尾，就在**第一次导出**时被静默从交付的 PSD 中删除；若该图层正是某个裁片的源图层，源栅格一并消失。 | - |
| CVM-006-R2-02 | P1 | rejected（已复核） | src/plugin-service/app/psd_export.py:319 | annotate_psd 在第 319 行按**删除前**的 descendants 顺序取 layers，却在第 322 行删除图层，随后把删除前的索引写进承载图层名（_carrier_name(name,index)）与路径资源。删除一旦发生，导出文档里承载图层声明的 L<索引> 就指向了另一个图层：可能静默指向错误的源图层，也可能指向承载图层自身从而让 _path_carriers 整篇放弃。 | - |
| CVM-006-R3-01 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:145 | 本次新增的 _is_blank_carrier 用 topil() 的波段判断空白，CMYK 承载图层的 topil() 只有 ('C','M','Y','K')、没有 'A' 波段，于是 _is_blank_carrier 返回 False，_drop_previous_export 不再删除上一轮自己写出的承载图层，裁片逐轮翻倍。同样的假阴性也发生在承载图层不再全透明时（用户在 Photoshop 里往载体上画了东西）。 | - |
| CVM-006-C01 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:426 | 导出→导入→再导出→再导入 会让同一裁片变成两个 region，且每多一轮就再翻一倍。annotate_psd 从不清理文档里已有的承载图层，_path_carriers 又把旧承载图层和新承载图层全部识别为裁片，正好复现了本次要修的『同一裁片变成两个 region』。 | - |
| CVM-006-C02 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:393 | _path_carriers 不检查 is_visible()，但 read_regions 主循环第 428 行会跳过不可见图层。用户在 Photoshop 里隐藏承载图层或『裁片路径』组后重新导入，会得到 0 个 region，同时 alpha 回退仍被禁用，且 skipped_layers 与 warnings 全空——调用方无法察觉裁片被丢掉。 | - |
| CVM-006-C03 | P1 | rejected（已复核） | src/plugin-service/app/psd_import.py:405 | 当路径资源名不可解析且没有同名源图层时，source 保持 None，第 405 行把承载图层自身的索引当作源图层索引返回，直接违反本函数 docstring 第 375-376 行声明的不变量（必须指向源图层，否则再导出会把空白承载图层当成源栅格）。 | - |
| CVM-006-C04 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:436 | 误判风险已确认可触发：用户自己 PSD 里任一『非组 + 名字以 " · 路径" 结尾 + 有矢量蒙版 + topil() 含 alpha 通道且 alpha 全 0』的图层，都会让 carriers 非空，从而对整个文档禁用 alpha 自动描边。真实纸样图层因此一个 region 都不产出，且无任何 warning。 | - |
| CVM-006-C05 | P1 | rejected（已复核） | src/plugin-service/app/psd_import.py:386 | resource_index 以 slug 为键并用 setdefault 只保留第一条，同名裁片来自不同源图层时所有承载图层都被映射到同一个源图层索引；且结果依赖 image_resources 的迭代顺序，同一文档换个槽位顺序就得到另一组索引。 | - |
| CVM-006-R2-03 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:424 | 本次新加的 all-or-nothing 校验 `if layers[source].is_group() or source in carrier_indexes: return {}` 会因为**一个**承载图层的源是组，就把整篇文档的承载图层机制全部关掉：所有承载图层退化成普通矢量图层（region 名字带 ` · L<n> · 路径` 后缀、layer_index 指向空白承载图层），同时 alpha 回退重新启用，同一裁片再次变成两条 region——正是本次要修的缺陷。 | - |
| CVM-006-R3-02 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:398 | 本次新增的『遇到不可见承载图层就整篇 return {}』并不是干净回退：承载机制一旦关闭，read_regions 仍会给每个可见承载图层自己的矢量蒙版产出 region，同时源图层重新走 alpha 描边，于是同一裁片被报两次，且这些多余 region 的名称带 ' · L<n> · 路径' 后缀、layer_index 指向空白承载图层。合并布局下隐藏的那一片仍然丢失，只是被一条整层 alpha region 顶替。 | - |
| CVM-006-R4-01 | P1 | rejected（已复核） | src/plugin-service/app/psd_import.py:428 | 导入侧去重键是 (裁片名, 声明源索引)，完全忽略路径资源的 ordinal，因此「同名且同源层」的两个真实裁片会被合并成一条，静默丢片；legacy（无 L 标签）同名载体即使来自不同源层也一起被合并。导出侧仍然为它们写了两个载体图层和两条 ordinal 资源，所以这是导入侧单方面的丢失。 | - |
| CVM-006-R4-02 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:432 | 只要文档里出现一个「无法归属」的载体形态图层（外来用户图层、声明索引越界、numpy() 抛异常），_path_carriers 就返回 ({}, shaped) 并抑制全部载体形态图层，同时 read_regions 因为 carriers 为空又重新打开 alpha 兜底。结果：真实导出里所有已确认的钢笔路径被丢弃，合并布局的 N 个裁片塌成 1 条整层 alpha 轮廓，skipped_layers 与 warnings 都不提示。 | - |
| CVM-006-C06 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:109 | _carrier_name 先拼后缀再截断到 255 字符，裁片名超过 250 字符时 ' · 路径' 后缀被截掉，_path_carriers 完全认不出承载图层，alpha 回退被重新启用，同一裁片又变成两个 region（一个 alpha 一个 vector）。 | - |
| CVM-006-R3-03 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:171 | R2-01 只被收窄、未被关闭：_drop_previous_export 在 (a) 文档已含本模块写出的 Cut 路径资源（had_resources=True）或 (b) 图层名带 ' · L<n>' 标签时，仍会删除用户自有的、全透明且带矢量蒙版的 ' · 路径' 图层。 | - |
| CVM-006-C07 | P2 | rejected（已复核） | src/plugin-service/app/psd_import.py:400 | 导入侧对 base 做了 .strip()，导出侧 _set_path_resource 用未 strip 的原始名算 slug，两边键不一致；带首尾空白的裁片名会资源查找失败，退到 by_name 也失败（源图层名带同样的空白），最终 layer_index 指向承载图层自身。 | - |
| CVM-006-R5-01 | P2 | open（已复核） | src/plugin-service/app/psd_import.py:396 | 按用户决策删除全部证据门（L 标签 / 本模块路径资源 / 源索引可解析）后，_carrier_shaped_layers 只剩形态判定：任何「非组 + 名字以 " · 路径" 结尾 + 有矢量蒙版 + 透明通道全 0 或无法判定」的用户自有图层都会被 read_regions 主循环跳过（psd_import.py:421），其矢量蒙版本应产出的 region 静默消失，既不进 skipped_layers 也不进 warnings。 | - |
| CVM-006-C08 | P2 | fixed（已复核） | src/plugin-service/tests/test_psd_source_export.py:245 | 新增测试只对 read_piece_paths 断言，没有一条对 read_regions 的 layer_index 在槽位耗尽（>18 片）场景做断言，因此 C03 的退化路径完全无测试覆盖；该场景在真实拼版里很常见（DH1036 一层 5 片，多层叠加很容易超过 18 片）。 | - |
| CVM-006-C10 | P3 | rejected（已复核） | src/plugin-service/app/psd_export.py:105 | _carrier_name 的 docstring 声明识别规则是『后缀 + 矢量蒙版』两条，而导入侧 _path_carriers 实际要求『后缀 + 非组 + 矢量蒙版 + alpha 全透明』四条；被评审的常量契约与实际判定不一致，后续维护者按 docstring 写代码会漏掉透明性条件。 | - |
| CVM-006-R2-05 | P3 | rejected（已复核） | src/plugin-service/app/psd_export.py:151 | _drop_previous_export 只删承载图层，不删上一轮遗留的空『裁片路径』组；每再导出一次，交付的 PSD 里就多一个空组，层数单调增长。 | - |
| CVM-006-R2-06 | P3 | advisory（已复核） | src/plugin-service/app/psd_export.py:113 | _carrier_name 为了保住 L 标签与后缀，把裁片名截断到 245 字符；裁片名 ≥246 字符时 read_regions 返回的 region 名字被静默截短，再导出时名字进一步与原始裁片名不一致，且两个共享 245 字符前缀的长名会撞成同一个承载图层名。 | - |
| CVM-006-R4-03 | P3 | advisory（已复核） | src/plugin-service/app/psd_export.py:138 | 不再删除图层后，每轮导出都会新增一层载体（合并布局还额外新增一个空的 裁片路径 组），图层数随导出轮数线性无限增长。实测文件体积与导入耗时增长都很小，但 Photoshop 侧会看到不断堆叠的空白图层与空组。 | - |
| CVM-006-R5-02 | P3 | advisory（已复核） | src/plugin-service/app/psd_export.py:143 | 导入侧简化后，导出侧两处 docstring 描述的机制已不存在：_drop_previous_export 声称「re-import de-duplicates carriers by piece name instead」（已无任何按裁片名去重），_carrier_name 声称「so a re-import can locate the source layer even when every path-resource slot is already taken」（重新导入不再定位源图层）。同时产生三处死代码：L 索引标签在读侧零消费者、parse_path_resource 零调用、psd_import.py:11 导入的 CARRIER_SUFFIX 未使用。 | - |
| CVM-006-C09 | P3 | fixed（已复核） | src/plugin-service/app/psd_import.py:397 | 承载图层判定里的 topil() 异常被 except Exception 静默吞掉，承载图层随即不被识别，alpha 回退重新启用，同一裁片又会出现两条 region，而调用方拿不到任何提示。 | - |
| CVM-006-R2-04 | P3 | rejected（已复核） | src/plugin-service/app/psd_import.py:419 | ordinal 配对计数器 used[slug] 只在走资源分支时递增；带 L 标签的承载图层直接用 declared 索引、不消耗 ordinal。同一文档里 L 标签与旧命名混用时，旧命名那条会取到已被 L 标签那条占用的资源，两个同名裁片被映射到同一个源图层。 | - |
| CVM-006-R4-04 | P3 | rejected（已复核） | src/plugin-service/app/psd_import.py:428 | 「后出现覆盖先出现」实际是「descendants() 顺序里靠后的覆盖靠前的」，没有任何时间戳或 ordinal 兜底。正常导出时新载体追加在文档末尾，因此取到最新路径；但用户在 Photoshop 里把较新的载体拖到较旧载体之前后，导入会静默取到旧路径，且没有任何提示。 | - |
| CVM-006-R6-01 | P3 | advisory（已复核） | src/plugin-service/app/psd_import.py:376 | 内存护栏把「无法判定」与「透明」等同：bbox 面积超过 CARRIER_TRANSPARENCY_MAX_PIXELS 的**不透明**载体形态图层现在也会被抑制并跳过，而护栏存在前它会正常产出 region。 | - |
| CVM-006-R3-04 | P3 | advisory（已复核） | src/plugin-service/tests/test_psd_source_export.py:235 | 本次新增的三条测试无法发现本次引入的 R3-01/R3-02/R3-03：隐藏载体用例只断言 res['regions'] or res['skipped_layers']（5 条重复 region 也能通过），首次导出的外来图层用例只覆盖 had_resources=False 且名字不带 L 标签，也没有 CMYK 再导出清理的用例。 | - |
| CVM-006-R4-05 | P3 | advisory（已复核） | src/plugin-service/tests/test_psd_source_export.py:230 | 新增/保留的测试断言强度仍不足以发现本轮的 R4-01 与 R4-02：隐藏载体用例只断言「regions 或 skipped_layers 非空」且只有单载体文档；外来图层用例只覆盖纯外来文档，并把「guide 不出现在 regions 里」写成了期望，等于把抑制行为固化成了契约。 | - |
| CVM-006-R5-03 | P3 | advisory（已复核） | src/plugin-service/tests/test_psd_source_export.py:164 | 23 个源导出测试能捕获「载体变成裁片」这一主回归，但对 _carrier_shaped_layers 四个判定条件中的三个（透明通道全 0、必须有矢量蒙版、必须非组）零覆盖：去掉任一条件，23 个测试仍全绿。 | - |
