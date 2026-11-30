已收紧左外弧检查，本轮未修改拟合代码，也不宣称 F-02 已关闭。

真实 PSD：

`e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd`

左外弧现在通过转折角点自动定位：

- 完整范围：锚点索引 0–9，共 10 个连续锚点。
- 端点：`(268.36,152.89)` → `(18.19,585.00)`。
- 全片最左锚点：索引 9，`(18.19,585.00)`，包含在弧段内。
- 两端均满足 `turn dot < 0.5`。
- 整段 bulge：`25.14103 px`，未被拉直。
- 不再使用固定的 `anchors[1:8]`。

验证结果：

- `.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
  - 24 tests，`OK`
  - 退出码 0
- `.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`
  - 4 tests，`OK`
  - 退出码 0，真实 PSD 未跳过
- `git diff --check`
  - 退出码 0

未执行 `git add`，未提交，未修改任务状态、`reviews/` 或 F-01。