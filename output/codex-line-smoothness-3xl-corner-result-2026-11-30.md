已仅修复 3XL 后片左右两个局部拐角；不代表总体线条问题已解决，P-09 状态未改。

改动：

- 修改 [`_bridge_small_edge_notches`](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/app/curve_fit.py:476)：避免把贴裁块侧边、仅单侧延续的真实凸角楔形当成小缺口填平。
- 新增独立 3XL 回归用例 [`Real3XLBackCornerRegression`](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/tests/test_psd_contour_regression.py:72)，文件缺失时跳过，不进入 2XL `setUpClass`。
- 未修改半径 9、`max_err=.85`、直边门、逃逸投影或既有阈值。

测量结果：

- 左侧改前：`(1.57895,2723) → (0,2735) → (19,2736.52637)`，转折 `-0.050643`，中心线距离约 `6.32px`（当前测试栅格取整口径为 `7.0px`）。
- 左侧改后：角点 `(0,2725)`，转折 `0.044707`，距离 `1.0px`。
- 右侧改前：`(6163,2735) → (6166,2735) → (6163.78955,2721)`，转折 `-0.155957`，距离 `6.082763px`。
- 右侧改后：角点 `(6166,2725)`，转折 `0.051302`，距离 `1.0px`。

红灯证据：

- 新增用例首次运行：退出码 `1`，`1` 个用例，`0` 跳过。
- 失败：左窗口 `7.0px > 1.5px`。

最终验证：

- `python -m unittest tests.test_pattern_notches tests.test_auto_psd`
  - 退出码 `0`
  - `27` 个用例
  - `0` 跳过
- `python -m unittest tests.test_psd_contour_regression`
  - 退出码 `0`
  - `8` 个用例
  - `0` 跳过

独立对抗评审最终 `PASS`，开放 `P0/P1` 为零。未执行 `git add`，未提交，未改 `reviews/` 或任务板状态，也未操作 8765 服务。