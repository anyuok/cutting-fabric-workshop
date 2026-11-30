不要停。你量到的左 11、右 2、峰值都是 1px，就是这个缺口。先前写的 7 和 3 只是另一种采样，不必相等。两边都大于 0，就继续修。

把测量收成测试里的一个函数，改前改后都用它。填充方式和 `tests/test_psd_contour_regression.py` 里的 `_filled_outer_path` 一样：每段 32 个三次采样，`endpoint=False`，再 `fillPoly`。窗口仍是左右尖点各 x 方向 20px、y 方向 16px，对照 prepare 之前的原始 alpha。页面路径不变：整层 `前片` 的 `prepare_pattern_alpha`，再 `_merged_piece_alphas`，再 `mask_paths`。

先让这条检查在当前代码上失败，失败数就用你这次的口径，不必凑成 7 和 3。然后只改拟合，直到同一个函数在左右窗口都返回 0。不要靠放宽 ≤1.5 的旧检查通过。

其余禁止不变：不 `git add`，不改 `reviews/` 和任务板，不把 P-09 标完成，不重启 8765，不放宽 `0.85`、半径 9 和 2XL 检查。

跑完仍执行并写下退出码：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`
