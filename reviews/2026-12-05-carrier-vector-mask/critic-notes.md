# Critic 验证记录 — 2026-12-05-carrier-vector-mask

评审人：general-purpose-1（独立攻击者，未参与提议）。本机未安装 Photoshop，所有 Photoshop 可见性结论均标注为未验证。

## 0. 环境与基线

```
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && git diff --stat -- src/plugin-service/app/psd_export.py src/plugin-service/tests/test_psd_source_export.py
  psd_export.py               | 133 ++++++++++++++--
  test_psd_source_export.py   | 168 +++++++++++++++++++--
  2 files changed, 276 insertions(+), 25 deletions(-)

cd src/plugin-service && "C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe" -m unittest tests.test_psd tests.test_psd_import tests.test_psd_samples tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export
  Ran 46 tests in 64.776s — OK
```

psd_tools 版本实测 `1.27.0`；`Resource` 枚举中 2000–2999 只有 18 个 PATH_INFO 槽位：
`[(2000,'PATH_INFO_0')...(2009,'PATH_INFO_9'),(2990,'PATH_INFO_990')...(2997,'PATH_INFO_997'),(2999,'CLIPPING_PATH_NAME')]`
→ `PATH_SLOTS`（psd_export.py:11）的 18 槽上限与库一致。

## 1. 我实际执行的验证命令

| 脚本 | 命令 | 产出 |
|---|---|---|
| critic-verify.py | `cd src/plugin-service && python reviews/2026-12-05-carrier-vector-mask/critic-verify.py` | V1–V9（V2/V3/V4/V5/V6/V7/V9 有结论） |
| critic-verify2.py | 同上，换脚本名 | V1b/V2b/V10/V11/V11b/V12/V13/V14/V16 |
| critic-verify3.py | 同上 | batch3.txt：V1c/V17/V18/V19/V20/V22/V23 |
| critic-verify4.py | 同上 | batch4.txt：V1d/V24/V25/V26 |
| critic-verify5.py | 同上 | batch5.txt：V27/V28/V21b |

关键库源码取证（只读）：
- `psd_tools/api/layers.py:3113-3206`（`PixelLayer.fromarray`）与 `:3173-3186`（`planes=get_color_channels(psd)`、`if channels > planes`）
- `psd_tools/api/utils.py:281-310`（`get_color_channels` = `EXPECTED_CHANNELS[color_mode]`，与 header 通道数无关）
- `psd_tools/api/pil_io.py:134-144`（`encode_opaque_channel`）
- `psd_tools/api/psd_image.py:295-325`（`save()` 仅在 `is_updated()` 时重算预览）

## 2. 已验证为“无缺陷”的维度（不是找不出问题就跳过）

- **RGB 源文档像素不被改动**：critic-verify4.py V26 — 源图层 `bbox` 前后均为 `(10,10,170,90)`、`numpy_equal=True`、`has_vector_mask=False`。critic-verify.py V1/V10 — `composite(force=True)` 前后 `changed_px=0`。
- **承载图层 alpha 在文件中真为 0**：critic-verify4.py V1d — `channel_ids=[-1,0,1,2]`、`numpy_shape=(120,200,4)`、`numpy_max=0.0`（解码后 R/G/B/A 全 0）、`opacity=255`、`visible=True`、`blend=NORMAL`。即“不透明度和混合模式中性 + 像素全透明”，Photoshop 不会画出任何东西。
- **`psd._updated=False` 与新增图层的交互**：critic-verify4.py V25 — `stored_preview_identical=True`、`updated_flag=False`。承载图层不会污染存储预览；`refresh_preview_tiled` 的 `composite(force=True)` 也不画矢量蒙版（V10 `hidden_source_changed_px=0`）。
- **文档级路径 blob 结构符合 Adobe 规范**：critic-verify3.py V19 — `blob_len=182`（7×26）、`record_selectors=[6,8,0,2,2,2,2]`（fill rule / initial fill / 闭合子路径长度 / 4 个 unlinked knot），无越界记录。
- **`_path_blob_to_paths` 的 `is_closed` 过滤正确**：V20 — `PathFillRule`/`InitialFillRule` 无 `is_closed`，`ClosedPath` 有；过滤不会误丢子路径。
- **write/read 归一化互逆**：work_size 归一化写入、`psd.size` 反归一化读回，V7/V14 坐标一致。
- **无跨调用状态泄漏**：V16 — 两次同参数导出字节完全相同（`same_output=True`）。
- **槽位分配不产生重复资源**：`Resource` 是 IntEnum，`Resource(2000)==2000` 同哈希同键，`used` 集合覆盖两种键型。
- **并发/租户**：两个函数都是对每次 `open_psd` 的新文档做纯计算，无共享可变状态；本服务是本机单用户（server.py），本次改动未引入租户边界。
- **契约**：grep `contracts/`、`docs/02-设计/` 未发现对导出 PSD 图层结构或矢量蒙版归属的约束，因此移除源图层矢量蒙版不违反已批准契约（但造成 CVM-006 的往返回归）。

## 3. 每条 finding 的证据锚点

| ID | 级别 | 证据 |
|---|---|---|
| CVM-001 | P0 | V2b：`changed_pixels=1680`、`changed_bbox=(19,19,59,59)`、`sample_before=[0,0,0,0]→sample_after=[255,255,255,255]`、`carrier_channel_ids=[-1,0,1,2,3]` |
| CVM-002 | P1 | V17：`layer1_first_anchor=[9.999990463256836, 9.999997615814209]` vs `layer1_expected=[100,10]`、`layer1_correct=False` |
| CVM-003 | P1 | V11：19 片 `EXC ValueError: PSD 路径资源槽位已用尽`；V11b：18 片成功 |
| CVM-004 | P1 | V3：`EXC ValueError: Expected 1 or 2 channels for color mode GRAYSCALE, got 4` |
| CVM-005 | P1 | V18：`baseline_peak_mb=534` / `one_carrier_peak_mb=3464` / `zeros_plus_float32_peak_mb=3197`；V13：1/5/10 片 → 2.8/13.6/26.0 s、272.4/294.9/323.1 MB |
| CVM-006 | P1 | V27：NEW regions=2 `[('panel','alpha',0),('panel · 路径','vector',1)]` vs LEGACY regions=1 `[('panel','vector',0)]`；V28：3 片 → 4 regions |
| CVM-007 | P2 | V14：`carrier_bbox=(0,0,300,400)` in 600×800、`carrier_area_fraction=0.25` |
| CVM-008 | P2 | V4：`bogus_name_returns=1`、`bogus_first_anchor=[19.999992847442627,...]` |
| CVM-009 | P2 | V12：`carrier_names=['same · 路径','same · 路径']`、`first_anchor=[20,20]` vs `second_piece_expected=[50,20]` |
| CVM-010 | P3 | V21b：`names=['panel · 路径','panel · 路径 · 路径']`、`suffix_matches=2` |
| CVM-011 | P3 | 46 tests OK 的同时 V2b/V3/V11/V17/V27 全部复现缺陷 |
| CVM-012 | P3 | V5：`legacy_doc_resource_readback=0` |

## 4. 明确未能验证的项

- **Photoshop 真机可见性**（承载图层矢量蒙版是否真的在 Photoshop 里显示为可编辑钢笔路径）：本机无 Photoshop，未验证。这是本次改动的核心主张，目前只有 psd_tools 侧的结构正确性（V19/V20/V1d）作为间接证据。
- **文档级路径资源 + 承载图层矢量蒙版是否在 Photoshop 里造成路径重复/冲突**：未验证。V9 只确认文件里同时存在 1 条文档级路径与 1 个承载图层矢量蒙版（`doc_level_paths=[(2000,'Cut 001 | panel-320e00e73a | layer 0')]`、`carrier_vector_masks=[('panel · 路径',1)]`）。
- **历史版本文档级路径资源的真实命名**：仓库中 `psd_export.py` 只有一次提交（dbee127），无法从 git 取回“上一版”实现，故 CVM-012 只能标 advisory。
- **CMYK 端到端可达性**：`read_regions` 对 CMYK 文档返回 0 个 region（`CMYK read_regions OK regions=0`），因此 `/api/psd` 走不到；但 `ai_cutline.read_white_pieces`（ai_cutline.py:101-124）只用 `topil().convert("RGBA")`，不校验色彩模式，所以 `export_dh1036` 路径上 CMYK 源仍可到达 `annotate_psd`。该链路未做完整端到端复现（缺真实 AI 文件）。
