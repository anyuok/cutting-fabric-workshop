F-02 还开着，只剩弧线检查。不要宣称 F-02 已关闭，不要 `git add`，不要改 `reviews/`，不要动 F-01 和 `max_err=.85`。

底边检查可以保留。Critic 已核对：`y≥690` 的下标 14..18 就是两端角点之间的整段，5 个锚点，相邻 dy 为 3.44119、1.4748、-2.89787、-2.01812，没有约 0.49 px 台阶，bulge 仍约 4.916，两端角点还在。

还差左外弧。`anchors[1:8]` 只是角点 0 到角点 9 的中段。角点 0 是 `(268.36, 152.89)`，角点 9 是 `(18.19, 585.00)`，中间一共 10 个点，整段 bulge 约 25.14。下标 8 和最左角点 9 不在断言里。`len(anchors[1:8])==7` 在路径不少于 8 个锚点时必然成立。

把左外弧改成按两端转折 `<0.5` 的角点取整段，不要写死 `anchors[1:8]`。整段 bulge 保持这条弧现在的量级，并断言这段是全片最左的外弧。先让收紧后的检查在现有路径上仍能通过；如果当前拟合让整段被拉直或断开，再只改让这条弧保持弯曲和连续所需的代码。不要放宽 `0.85`，不要放宽底边的台阶检查。

解释器：`src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下直接执行。真实 PSD 用 `DEFAULT_2XL`。

跑完写出退出码：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

不要说方向问题已解决。
