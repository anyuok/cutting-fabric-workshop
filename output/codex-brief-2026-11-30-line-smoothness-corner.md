转角内切还没修。不要宣称线条问题已解决，不要把 P-09 标成完成，不要 `git add`，不要改 `reviews/`，不要改任务板状态。

仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2`。先读 `AGENTS.md`、`PLUGIN_AI.md`、`agent/rules/`、`docs/02-设计/线条流畅度问题与两步方案-2026-11-30.md`。只继续二维 PSD 线条流畅度里的转角内切。F-01、F-02 在 `reviews/2026-11-30-line-smoothness/critic.json` 里已是 fixed，门禁已 PASS，不要重开，也不要改那份评审。

## 已经落地，不要改回去

- `curve_fit._simplify` 对未闭合 span 用 `_polyline_keep(max_err=.85)`，相对原始 span，不放宽 `0.85`。
- `_span_segments` 在弦 escapes 时把端点收到边界带内，不得再交回同一条逃出弦。
- `contour_path` 的 `_smooth_open` 半径是 9。不要先改这个半径。只有探针证明半径 9 就是内切原因时才许动，而且浅弧、逃逸弦、袋底边、左外弧四条必须仍按现在的断言通过。
- 袋-2XL 底边按 `y≥690` 取整段，没有约 0.49px 台阶，bulge 仍大于 0.85，两端角点还在。
- 袋-2XL 左外弧按转折 `<0.5` 的角点取整段，包含全片最左点，bulge 大于 20，连续。不要写回 `anchors[1:8]`。
- `path_boundary_error` 现有上限 2.5px 不动，也不要用把它放宽来盖住这次的圆角。`path_outward_error` 的现有上限不动。内切是钢笔进到掩膜里面，不是钢笔飘到掩膜外面。

## 这次要修的

真实 PSD：

`e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd`

解释器：`src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下执行。文件不在就停下，不要换合成图宣布修好。坐标用图层掩膜上 `mask_paths` 的局部坐标，不是画布坐标。

先改代码之前，用当前拟合把下面四条量出来并写进回复。对不上就停下，不要改去修别的边：

1. 转角处钢笔向内部切进一小段。掩膜露出钢笔外的距离：左袖-2XL 约 2.4px，右袖-2XL 约 1.9px，都超过 1.5px。量法：外轮廓钢笔填成多边形，实体掩膜落在多边形之外的像素到钢笔边界的最大距离。
2. 前片-2XL 左侧短钩，三点约 `(11,1293)→(0,1293)→(0,3040)`。约 11px 的水平折接一条长竖边。
3. 下摆-2XL 在约 `(642,3033)`、`(2158,3033)` 各有约 8px 短折。
4. 现有 28 条测试是通过的。`path_boundary_error ≤ 2.5` 盖不住 1.9–2.4px 的这次内切，所以必须另写检查，不能靠那条旧上限。

## 做法

1. 复现并记录改前数字和实际锚点。
2. 先在 `tests/test_psd_contour_regression.py` 加上现在会失败的检查，跑一次，把失败留在回复里。检查要钉住：
   - 左袖-2XL、右袖-2XL 的「掩膜露出钢笔外」≤ 1.5px。
   - 前片-2XL 不再有上述短钩：约 8–15px 的短水平折接到左边界长竖边。真实角还在，左外竖边仍直。
   - 下摆-2XL 在这两个站位不再有约 8px 短折。该直的下摆仍直，真实角的转折仍 `<0.5`。
3. 再只改让这三处内切、短钩、短折消失所需的拟合。优先转角邻域。不要把直边门、`max_err=.85`、逃逸投影改松。
4. 若有合成直角能稳定复现「向内切进超过 1.5px」，可以在 `tests/test_pattern_notches.py` 加一条；加之前它必须先失败。复现不了就不要编一条总能过的合成测试。
5. 拟合改完后重启本仓库的服务。只动命令行含本仓库 `launch.py`、监听 `127.0.0.1:8765` 的进程。先停再起，不要开第二个。工作目录 `src\plugin-service`，命令：`.venv\Scripts\python.exe launch.py --no-browser`。`launch.py` 里已是 `debug=False`，不要改成 `debug=True`。起来后确认 `http://127.0.0.1:8765` 有响应。监听者不是这个仓库就不要杀，只在回复里写明。

## 禁止

- 不做缝份、布纹、刀口、效果图，不调用 SAM、Semantic-SAM、PartGLEE，不搬权重。
- 不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`、`reviews/`、任务板状态。
- 不把 P-09 或任何任务标成「完成」或「待验证」。
- 不 `git add`，不提交。
- 不放宽 `0.85`、底边台阶检查、左外弧 bulge、`path_boundary_error` 的 2.5、`path_outward_error` 的现有上限、外轮廓 IoU 下限（0.985 / 袋布里 0.90）。
- 不把真角修圆，不把真弧收成直线。
- 不安装新依赖。缺包就停下。
- 不把参考仓库的代码再抄进来。

## 跑完要留下的证据

在 `src\plugin-service` 下执行，把退出码、用例数、是否跳过写进回复：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

另外写明：改了哪个函数；四条改前改后的数字或锚点；服务重启后的地址和进程。真实 PSD 被跳过就不能写成通过。修不好就写还差什么，不要改口说方向问题或线条问题已解决。
