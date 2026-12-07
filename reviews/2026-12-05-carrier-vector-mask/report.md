# 对抗性评审报告 · 2026-12-05-carrier-vector-mask

- 范围：未声明
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 1 · P1 5 · P2 4 · P3 4

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| CVM-001 | P0 | fixed（已复核） | src/plugin-service/app/psd_export.py:113 | 承载图层在 CMYK 源文档上不是透明的：4 通道数组恰好等于 CMYK 的颜色平面数，psd_tools 因此不写透明度通道而写 encode_opaque_channel（全 255），承载图层变成不透明纯白，并在每条裁片路径内部把源图层像素盖成白色。docstring 第 111 行“carrier is fully transparent, so no source raster is clipped or hidden”对该色彩模式不成立。 | 承载图层通道数改为按文档色彩模式动态决定：planes=get_color_channels(psd)，数组用 planes+1 通道全 0。实测 RGB/CMYK/GRAYSCALE 导出后 composite 变化像素均为 0、承载图层 alpha min=max=0。新增 test_non_rgb_sources_export_without_touching_pixels。第 2、3 轮复核判定有效。 |
| CVM-002 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:185 | read_piece_paths 在同名源图层场景下返回错误裁片的路径：name_ok 一律给 rank 0，完全不看 index_ok 是否也成立，排序再按槽位号取最小，于是即使调用方同时给了正确的 source_layer_index，也会拿到同名另一图层的路径，且不报错。 | read_piece_paths 改为名称匹配优先：名称+索引 > 仅名称；仅索引命中不再压过名称匹配。新增 test_same_named_source_layers_read_back_by_index。第 2、3 轮复核判定有效（idx=1 → [100,10]）。 |
| CVM-003 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:149 | 本次改动引入 18 片的硬上限：合法槽位只有 2000-2009 与 2990-2997，第 19 片直接抛 ValueError，整个导出失败。上一版只写图层矢量蒙版，没有任何片数上限，因此这是容量回归。 | 第 2 轮判定首版修复无效（19 片导出成功但 p18 读回 [20,20]，误差 18px）。根因是 rank 让 index-only 命中压过名称匹配，且 18 条资源同属 layer 0 时静默取槽位最小者。现改为名称优先、无名称匹配时仅接受唯一索引命中，其余回退承载图层。第 3 轮复核判定有效：19 片每片 len=1 maxerr=0.0000，p18 首锚点 [38.0,20.0]。 |
| CVM-004 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:113 | 灰度/双色调源文档导出现在硬失败：4 通道数组对 GRAYSCALE（planes=1）既不等于 planes 也不等于 planes+1，psd_tools 直接抛 ValueError。上一版不新建任何像素图层，因此灰度源可正常导出。 | 与 CVM-001 同根因，已由动态通道数修复；灰度文档导出成功且零像素变化。第 2、3 轮复核判定有效。 |
| CVM-005 | P1 | fixed（已复核） | src/plugin-service/app/psd_export.py:113 | 为一块空白图层按整幅画布分配数组，在 12598x7049（DH1036 生产尺寸）上造成约 +2.9 GB 的瞬时内存尖峰：np.zeros((7049,12598,4)) 之后 psd_tools 的 fromarray 会做 astype(np.float32)/255.0，产生 4 通道 float32 全画布缓冲。这是 export_dh1036 的固定路径。 | 承载图层像素区改为路径包围盒（按文档/工作尺寸比例换算，外扩 1px）。第 2 轮实测 12598x7049 峰值 279MB（原 3464MB）、0.09s；6299x6906 全链路 263MB/0.20s。第 3 轮复核判定有效。 |
| CVM-006 | P1 | accepted_risk（已复核） | src/plugin-service/app/psd_export.py:226 | 导出的 PSD 重新上传回插件时不再往返用户确认的钢笔路径：源图层上的矢量蒙版被移除后，psd_import 在源图层上找不到 vector 路径，退回 alpha 自动描边，于是同一裁片变成两个 region（一个自动描边、一个承载图层），且承载图层 region 名字带“ · 路径”后缀。合并布局下 3 片会得到 4 个 region。 | 未修：需改 app/psd_import.py（识别承载图层并归并 region、跳过源图层 alpha 回退），超出本次 psd_export 变更范围，属独立变更需单独评审。当前影响：导出文件重新导入插件时，同一裁片会出现自动描边 region + 承载图层 region。需人工决策：修复或 accepted_risk。 |
| CVM-007 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:115 | 承载图层的像素范围是 work_size 而非文档尺寸。生产 /api/psd 路径的 work_size 是被 psd_import 缩小过的（超过 4096 边长或 1800 万像素即缩放），所以大文档上承载图层只覆盖画布左上角一小块，矢量蒙版在该范围之外不产生任何作用。 | 承载图层像素范围改为路径包围盒并换算到文档像素坐标。新增 test_carrier_pixel_box_covers_path_without_full_canvas。第 2 轮实测载体 bbox (19,29,121,181)。 |
| CVM-008 | P2 | open（已复核） | src/plugin-service/app/psd_export.py:182 | read_piece_paths 在裁片名不存在时，只要 source_layer_index 命中任何一条路径资源，就静默返回那一条（该源图层上第一片）的路径，而不是空列表。调用方无法区分“名称写错”和“路径存在”。 | 未修（P2）：名称不存在但索引唯一命中时仍返回该层路径；第 3 轮补充场景——18 槽边界落在 2 片组内部时，被耗尽的那片在其 layer index 上只有一条别人的资源，len(indexed)==1 仍会返回别人路径。需人工决策是否移除 index-only 兜底。 |
| CVM-009 | P2 | open（已复核） | src/plugin-service/app/psd_export.py:130 | 两个同名裁片产生完全相同的资源名与承载图层名，读回时只能拿到槽位最小的那一条，另一条被静默丢弃。_ascii_slug 的摘要只防“不同名撞 slug”，不防“同名”。 | 未修（P2）：同名裁片的资源名与承载图层名仍相同，读回只能取槽位最小的一条。需在入口做裁片名去重或拒绝重名，属行为变更。 |
| CVM-013 | P2 | fixed（已复核） | src/plugin-service/app/psd_export.py:228 | read_piece_paths 的承载图层回退分支（psd_export.py:233-238）在槽位耗尽场景下不可达：只要文档里存在任何一条 source_layer_index 相同的路径资源，index_ok 就会让 candidates 非空，rank=1 的最小槽位胜出，于是超出 18 槽的裁片静默读到别的裁片的路径。CVM-003 的降级因此只是把"导出硬失败"换成了"读回静默错误"，提议者"路径仍由承载图层矢量蒙版持有，read_piece_paths 回退分支新增承载图层匹配"的说法对 19 片场景不成立。 | 第 2 轮新增（P2）：槽位耗尽时读回静默返回别的裁片路径。已由读回规则修复，第 3 轮 repro 重跑返回 [38.0,20.0]（第 2 轮为 p00 的 [20,20]）。 |
| CVM-010 | P3 | fixed（已复核） | src/plugin-service/app/psd_export.py:100 | _carrier_name 的 docstring 声称“never collides with a source layer of the same piece”，但当源图层本身已以“ · 路径”结尾时，后缀过滤无法区分源图层与承载图层；测试自己也用同一个后缀做分类。 | _carrier_name docstring 改为如实说明：源图层名本身以该后缀结尾时无法仅凭名称区分，回退因此额外要求 has_vector_mask。第 2 轮判定有效；残留是测试仍用裸后缀分类。 |
| CVM-012 | P3 | fixed（已复核） | src/plugin-service/app/psd_export.py:178 | read_piece_paths 只接受名字匹配 `Cut NNN | slug | layer N` 的文档级路径资源，其它命名的路径资源被静默忽略；若历史上存在其它命名的文档级路径导出，那些文件通过 read_piece_paths 读不回任何路径。 | read_piece_paths docstring 已写明仅识别本模块写出的资源命名（Cut NNN \| slug \| layer INDEX），其它命名被忽略。第 2、3 轮判定有效。 |
| CVM-014 | P3 | fixed（已复核） | src/plugin-service/app/psd_export.py:228 | CVM-002 的 rank 排序引入反向回归：当裁片名正确但调用方传的 source_layer_index 与该裁片自身资源不符、却与另一裁片的资源相符时，现在静默返回另一裁片的路径；修复前 name_ok 恒为 rank 0，会返回名称正确的那一条。这是 CVM-008 同一行代码的另一表现，也是"index 压过 name"的直接代价。 | 第 2 轮新增（P3）：rank 排序反向回归，名称匹配被错误索引重定向。已由名称优先规则修复，第 3 轮 repro 重跑返回 p0 自己的 [10,10]；p0/p1 × idx{0,1,None,9} 共 8/8 通过。 |
| CVM-011 | P3 | fixed（已复核） | src/plugin-service/tests/test_psd_source_export.py:26 | 测试套件对本次改动最危险的四个维度完全没有覆盖：非 RGB 源文档、超过 18 片、同名裁片/同名源图层、导出后重新导入。已通过的 46 个测试无法发现 CVM-001/002/003/004/006。 | 第 2 轮判定仅部分修复（19 片用例只断言 len==1）。现已补几何断言，并新增 test_name_match_wins_over_a_wrong_layer_index、test_ambiguous_index_miss_falls_back_to_carrier。第 3 轮验证：注入第 2 轮规则后新用例失败，证明断言能捕获旧缺陷。tests.test_psd_source_export 14 个，PSD 相关 52 个通过。 |
