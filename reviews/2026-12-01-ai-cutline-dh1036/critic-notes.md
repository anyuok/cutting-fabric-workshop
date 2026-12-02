# Critic notes — AI cutline DH1036

解释器：`src/plugin-service/.venv/Scripts/python.exe`（Python 3.12.10，能导入 cv2、numpy、psd_tools）。未改用其他解释器。未改业务代码，未提交 git，未重启 8765。

## 实际跑过的命令

在仓库根目录：

- `git status --short`；`git diff --stat`；`git diff --name-only`
- `src\plugin-service\.venv\Scripts\python.exe -c "import sys,cv2,numpy,psd_tools; print(sys.executable); print(sys.version)"`
- 三个只读探针（脚本在 `%TEMP%`，不写仓库）：`critic_ai_cutline_probe.py`、`critic_ai_cutline_probe2.py`、`critic_ai_cutline_probe3.py`、`critic_ai_cutline_probe4.py`、`critic_ai_cutline_probe5.py`。工作目录 `src/plugin-service` 的模块路径由探针自行插入。探针调用 `app.ai_cutline.match_dh1036`、`classify_ai_paths`、`_fit_inner`、`_measure`，并单独解码 AI 私有流、打开 PSD「前片」。

未把提议者结果 JSON 里的自报数字当作证据。探针 4 用输出折线在文档坐标上重算。

## 维度

1. 外线，不是外接矩形硬套白片。`match_dh1036` 的大身折线与 AI 面积更大的那条重合：body-1 对 pair 0 外线 428 点，相似变换中位误差 0.00043 px，缩放 2.77552；body-2 对 pair 7 外线 460 点，中位误差 0.00041 px，缩放 2.77532。pair 0 内/外面积 1200675 / 1266935；pair 7 为 1186510 / 1252881。把外线最小外接矩形硬套到白片上时，相对实际输出的中位偏差是 67 px 和 135 px，且只有 49% / 25% 的点在白片外。实际输出在生产白片（面积 ≥ 1e6 且填充率 ≥ 0.4）上 outside = 1，边采样 8833 与 8521 个点无一落在白片内。用实现里的外沿距离在文档坐标重算，得到中位 7.64 / 7.10、95% 77.624 / 77.229、最大 79.265 / 82.165，与输出字段一致，最大 ≤ 85。

2. 内线中位高于约 2 px 时拒绝。`_fit_inner` 在真实一次匹配中被调用 28 次，参数全部是内线，没有外线。两片的全部 14 个码：获胜者中位 0.0（最大 1.91 与 2.324）；次优分别是 34.38 与 27.695，都高于 2。把 `_fit_inner` 的中位改成 5.0 后，`match_dh1036` 抛出 `ValueError: body 1 has no acceptable inner-line match; best=(5.0, 9.0)`，没有返回裁片。

3. 五片与包条。生产连通域是 2 个大身 + 3 条包条。大身配对下标 0 与 7，分别是两组里内线面积最小、残差唯一最小的码，没有复用。包条候选 42 条，长度只有约 4308.66 pt 与 4251.97 pt；输出用的是更长的那条。沿长轴量到所配白包条两端：三条都是左 75.17 px、右 75.17 px，按缩放 2.77542 换算各 9.555 mm，落在 7–13 mm。结果字段里的 10.0 mm 来自两条 AI 矩形的长度差，不是逐端量测；逐端量测仍在 7–13 mm 内。两端白块（约 77×289）与长白条之间各有一条贯通的深色线（例如 x=391 为 RGB 51,44,43，该列 289 行全非白），不是阈值把同一块误切开。

4. 测试断言的是 `match_dh1036` 返回值里的标量，阈值与任务书一致（内线中位 ≤ 1、最大 ≤ 3、覆盖 ≥ 0.99、外线中位 4–11、95% 74–80、最大 ≤ 85、长度 4308.7±1、伸出 7–13）。探针 4 用输出点在文档坐标重算出同一组外线数字，没有发现测试跟着另一套口径放行。

5. 越界文件。已跟踪改动只有 `src/plugin-service/app/psd_import.py` 与 `src/plugin-service/tests/test_psd_contour_regression.py`。`ai_cutline.py` 与 `test_ai_cutline_dh1036.py` 不引用 `psd_import`、`curve_fit`、`psd_export`。本次新文件不依赖那两份未提交改动。

6. 短开放线。私有流运算符计数：`S` 5421、`s` 70、`m` 5491。开放线 5421 条，最长 20 点、51.4 pt。`S` 之后没有不经 `m` 再被 `s` 收成闭合线。闭合线 70 条与模块返回数一致：28 条大身 + 42 条细矩形，没有把开放线算进裁片。
