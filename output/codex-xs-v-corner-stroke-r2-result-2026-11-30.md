已仅修 `_layer_outer_stroke_width` 两条 P1。

- 改用 `Effects.find('Stroke', enabled=True)`，同时尊重总开关和单条描边开关。
- 外部、缺位置：`size × scale`
- 居中：`size × scale ÷ 2`
- 内部：`0`
- XS 结果保持 `11.111109px`。

测试：

- 新检查首次失败：退出码 `1`，`1` 个用例。
- 指定组合：退出码 `0`，`21` 个用例，`0` 跳过。
- 独立 Critic/Judge：`PASS`，无未关闭 P0/P1。

仅改动 [psd_import.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/app/psd_import.py) 和 [test_auto_psd.py](E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/tests/test_auto_psd.py)。未改 V 口、圆角、游离轮廓过滤、P-09、任务板或 `reviews/`；未执行 `git add`，未操作 8765。