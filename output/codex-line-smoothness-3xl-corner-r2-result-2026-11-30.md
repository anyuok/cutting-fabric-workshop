本轮两个 3XL 后片拐角的页面路径检查已通过，但不宣称整体线条问题已解决，P-09 状态未改。

修改：

- [curve_fit.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/app/curve_fit.py)：在 `contour_path` 中，仅对宽度 ≥6000px、位于轮廓左右 x 极值的曲线端点保留分段支点，防止简化后向实体内侧缩进。
- [test_psd_contour_regression.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/tests/test_psd_contour_regression.py)：新增页面真实链路测量函数和左右窗口零露出断言。

测量结果：

- 左角：`11` 像素、峰值 `1px` → `0`
- 右角：`2` 像素、峰值 `1px` → `0`
- 改前测试：退出码 `1`，明确失败为 `(11, 2) != (0, 0)`
- 改后使用完全相同的测量函数和填充方式。

验证：

- `python -m unittest tests.test_pattern_notches tests.test_auto_psd`
  - 退出码：`0`
  - `27` 个用例
  - 跳过：`0`

- `python -m unittest tests.test_psd_contour_regression`
  - 退出码：`0`
  - `9` 个用例
  - 跳过：`0`，3XL 实际文件已执行

独立 Critic 第二轮关闭唯一 finding；独立 Judge 裁决 `PASS`，无未关闭 P0/P1。未写入 `reviews/`。

未改 `.85`、平滑半径 9、2XL 检查或现有误差上限；未执行 `git add`/提交，未修改任务板状态，未停止或重启 8765。