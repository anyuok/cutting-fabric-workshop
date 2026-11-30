3XL 后片左右拐角，用户再看仍然有内切。上一轮把中心线距离收到 1.0px 并让 ≤1.5 的检查通过，这不能算修好。不要宣称线条问题已解决，不要把 P-09 标成完成，不要 `git add`，不要改 `reviews/`，不要改任务板状态。不要停、不要重启 8765。

仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2`。只修这两个拐角。解释器 `src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下执行。

## 不要改回去

- `_simplify` 未闭合仍是 `_polyline_keep(max_err=.85)`。`_smooth_open` 半径仍是 9。逃逸弦仍把端点收进边界带。
- 2XL 已有检查、外轮廓 IoU、`path_boundary_error` 的 2.5、`path_outward_error` 的现有上限，都不放宽。
- 现有 `test_back_side_to_diagonal_corners_follow_mask` 的 ≤1.5 不要当成这次通过的依据，也不要放宽它来盖住新问题。

## 页面实际路径，测试必须走这条

`read_regions` 不是把裁片紧裁到 x=0 再拟合。像素层 `前片` 先 `prepare_pattern_alpha`，再 `_merged_piece_alphas`（`FIT_PAD=48`），然后对那块 crop 调用 `mask_paths`。上一轮回归把后片紧裁到边界，左右角都贴着 crop 边缘，和页面不是同一条路径。

测试文件：

`e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\1. 8010\款式1-1791516351893508766\未制作\3XL.psd`

后片是 `left<100` 且 `top<200` 的那块最大岛。当前这条页面路径上：

- crop 形状约 `(3730, 6215)`，原点 `(0, 0)`，实体 bbox `(0, 47, 6167, 3635)`。右角在 crop 里面，离右缘约 48px，不在 `x==width-1`。
- 左角锚点约 `(76.26,2615) → (0,2772) → (224,2893.47)`，手柄与锚点重合。
- 右角锚点约 `(5994,2865.95) → (6166,2772) → (6053.37,2538)`，手柄与锚点重合。
- 用填充钢笔多边形去盖「prepare 之前」的原始 alpha。以左尖 `(0,2772)`、右尖 `(6166,2772)` 为中心，x 方向 20px、y 方向 16px 的窗口里，原始实体落在钢笔外的像素：左边 7 个，峰值 1px，在 `(1,2769)`；右边 3 个，峰值 1px，在 `(6165,2769)`。用户放大后看到的就是这两侧角上的这点缺口。

先改代码前把这四个数字再打印一遍。对不上就停下。

## 做法

1. 先加一条现在会失败的检查，跑一次，把失败留在回复里。检查要调用和页面相同的 `prepare_pattern_alpha` + `_merged_piece_alphas` + `mask_paths`，并对照 prepare 之前的原始 alpha，不要只量 prepare 之后的边界。两个窗口里，原始实体落在填充钢笔外的像素必须是 0。左右都要查。文件不在则跳过，不要写进只认 2XL 的 `setUpClass`。
2. 再只改让这两个角的原始像素被钢笔盖住、角上不再向内缺一截所需的拟合。缺的是角上那几个像素，不要去填整片。真角还在，两侧长斜边仍是多段。
3. 改完用同一条页面路径再量这两个窗口。两个都是 0 才算这轮通过。仍用紧裁 crop、或仍用 ≤1.5 的中心线距离宣布通过，这轮不算数。

## 禁止

- 不做缝份、布纹、刀口、效果图，不调用 SAM、Semantic-SAM、PartGLEE。
- 不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`、`reviews/`、任务板状态。
- 不把 P-09 标成完成或待验证。不 `git add`，不提交。
- 不安装新依赖。不重启服务。

## 证据

在 `src\plugin-service` 下执行，写下退出码、用例数、是否跳过：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

写明改了哪个函数，以及两个窗口改前改后的露出像素数。3XL 被跳过就不能写成通过。
