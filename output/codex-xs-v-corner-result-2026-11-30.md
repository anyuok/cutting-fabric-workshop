已修正 XS 前片指定的三处问题，但不代表整体线条问题已解决，P-09 状态未改。

改动：

- [curve_fit.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/app/curve_fit.py)
  - 修改 `mask_paths`：按父组最大 `OUTSIDE` 描边外推外轮廓，透明补边后拟合，内孔不外推。
  - 新增窄长 V 口平底收尖逻辑，尖角手柄与锚点重合。
  - 过滤主裁片之外的小游离外轮廓。
- [psd_import.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/app/psd_import.py)
  - 新增 `_layer_outer_stroke_width`。
  - 描边取 `8 × 138.8888676961263% = 11.111109px`，不是与 `3px` 叠加。
- [test_psd_contour_regression.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/tests/test_psd_contour_regression.py)
  - 增加独立 XS 前片用例；当前机器未跳过。

量测对比：

| 指标 | 改前 | 改后 |
|---|---:|---:|
| 外轮廓总锚点 | 463 | 87 |
| V 左侧锚点 / 平均间距 | 79 / 18.48px | 11 / 116.97px |
| V 右侧锚点 / 平均间距 | 77 / 19.93px | 10 / 133.33px |
| V 两侧 `<15px` 锚点对 | 100 | 0 |
| 外黑沿到钢笔 p95 | 11px | 1px |
| 白片边缘到钢笔中位距离 | 约 0px | 10.44px |
| 领口上方游离路径 | 2 条、共 23 个锚点 | 0 |
| 外推边界偏差 `>2px` 锚点 | 446 | 0 |

V 尖最终坐标：

- 图层局部：`(1340.667, 1480.500)`
- 页面工作尺寸：`(3357.736, 2164.397)`

验证：

- 首次 XS 检查：退出码 `1`，`1` 个用例，按预期失败于 `3 != 1` 游离路径。
- `tests.test_pattern_notches tests.test_auto_psd`：退出码 `0`，`28` 个用例，`0` 跳过。
- `tests.test_psd_contour_regression`：退出码 `0`，`11` 个用例，`0` 跳过。
- 独立 Critic 发现的补边裁切 P1 已返工并复核为 `fixed`；独立 Judge 裁决 `PASS`，无未关闭 P0/P1。

未改 `reviews/`、任务板状态、P-09、契约、默认 2XL；未执行 `git add` 或提交；未停止或重启 8765。