# 描点脱离文件：诊断材料（2026-11-30）

> 给独立评审专家的证据包。不含方案结论。

## 用户反馈

用户上传截图（795×766），反馈“描点脱离了文件”。用户描述两种输入形式：

1. 裁片已经整合成一个文件；
2. 裁片还是分开的但里面有描边效果。

用户提议：“可以把描边效果关闭做识别，识别后导出再打开，会不会效果会好；目前因为多线性导致错误。”

## 截图量测

- 蓝色路径像素 2294 个，66 个可聚类蓝点/线段。
- 蓝点到最近深色（灰度 < 90）像素距离：中位 6.7px，p25 6.0px，p75 7.0px，p95 7.3px。
- 放大图 `output/screenshot-zoom-left.png` 显示：从透明棋盘格向右依次是蓝线、约 3–8px 黑带、白片。蓝线在黑带外侧的透明区，未贴黑带外沿。
- 蓝点间距约 10–20px，明显密于生产钢笔。

## 代码与运行事实

- 当前仓库 `src/plugin-service/app/psd_import.py`、`curve_fit.py` 含未提交改动：按父组描边计算 `outer_offset`，外推外轮廓到黑带外沿，内孔不外推。
- 当前仓库代码对最近上传 PSD（`local_data/psd-sources/6027c61689944c7f8c47bf175aeaacf8.psd`，6299×5015，工作 4096×3261）输出：10 个区域描点到黑边距离中位 1px、p95 ≤ 2px（页面工作图）。
- 运行中的 8765 服务返回相同锚点数（前片 87、后片 211 等），说明服务加载的是当前仓库代码，而非旧的 `E:\anyu_work\new_pattern-workshop\pattern-workshop`（旧代码锚点数前片 249）。
- 旧工坊代码 `mask_paths` 无 `outer_offset` / `align_outer_ink`，输出描点贴白片内沿（到黑边约 3px）。
- 项目目录还有另一服务进程 `E:\anyu_work\new_pattern-workshop\pattern-workshop\launch.py`（17:32 启动，端口未确认），可能与 8765 并存。

## 导出闭环量测

把当前仓库识别结果经 `annotate_psd` 写入源 PSD 存档（`output/roundtrip-test.psd`），重新读取矢量蒙版并按图层局部坐标量测路径到黑边距离：

| 裁片 | 路径点数 | 到黑边中位 | p95 | >3px 点数 |
|---|---:|---:|---:|---:|
| 门襟外-XS | 96 | 0 | 0 | 0 |
| 门襟垫-XS | 61 | 0 | 0 | 0 |
| 前片-XS | 87 | 0 | 9.0 | 9 |
| 贴布-XS | 24 | 0 | 98.6 | 6 |
| 右帽-XS | 213 | 0 | 0 | 0 |
| 右袖-XS | 116 | 0 | 0 | 0 |
| 左帽-XS | 226 | 0 | 0 | 0 |
| 左袖-XS | 106 | 10.0 | 10.6 | 92 |
| 后片-XS | 211 | 0 | 0 | 0 |
| 门襟里-XS | 96 | 0 | 0 | 0 |

说明：个别裁片在合成预览里贴边，但导出后在图层局部预览上出现 9–99px 偏离；需判定这是 psd-tools 预览/图层效果渲染差异，还是真实导出缺陷。

## 相关实现位置

- `src/plugin-service/app/curve_fit.py`：`mask_paths`（615）、`_expanded_outer_mask`（609）、`_outer_pixel_edges`（593）、`contour_path`（407）、`prepare_pattern_alpha`（504）。
- `src/plugin-service/app/psd_import.py`：`_layer_outer_stroke_width`（22）、`read_regions`（141）、`_merged_piece_alphas`（103）。
- `src/plugin-service/app/psd_export.py`：`_paths_to_curves`（73）、`annotate_psd`（92）。
- `src/plugin-web/app/main.js`：`render`（11）、PSD 导入分支（58 起）。

## 相关评审与任务记录

- `reviews/2026-11-30-stroke-outset/critic.json`：两条 P1（总开关、CENTER/缺位置）标记 open，但当前代码已包含修复，缺 `report.md` 与状态同步。
- `reviews/2026-11-30-line-smoothness/report.md`：PASS，F-01/F-02 fixed。
- `docs/07-计划/插件实现任务板-v0.1.md`：P-09 状态“待开始”，证据“【待填】”。
- `output/codex-brief-2026-11-30-xs-v-corner.md`、`output/codex-xs-v-corner-result-2026-11-30.md`：XS 前片修复任务与结果，要求不宣称整体完成。

## 待评审问题

1. 用户截图里的“脱离”最可能来自 A) 导出 PSD 在 Photoshop 中的路径显示、B) 旧服务代码、C) 当前代码某种输入形式？请用证据判断。
2. 对“整合成一个文件”和“分开且带描边效果”两种形式，识别应使用哪条线作为权威边界？如何避免“多线性”跳线？
3. 用户提出“关闭描边效果做识别，识别后导出再打开”是否可行？如果可行，应该在插件内自动完成还是作为用户操作步骤？
4. 若要修复，应以哪些命令和量测作为验收证据？哪些任务板字段可以更新，哪些不能标完成？
