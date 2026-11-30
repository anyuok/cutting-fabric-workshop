只修 `_layer_outer_stroke_width` 的两条 P1。不要动 V 口收尖、圆角外推和游离轮廓过滤。不要宣称线条问题已解决，不要改 P-09，不要 `git add`，不要改 `reviews/`，不要改任务板。不要停、不要重启 8765。

仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2`。解释器 `src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下执行。

当前 `src/plugin-service/app/psd_import.py` 的 `_layer_outer_stroke_width` 直接 `for effect in effects`，只保留 `position.name=='OUTSIDE'`。

1. 总开关 `masterFXSwitch` 关闭时仍会计入描边。`Effects.find('Stroke', enabled=True)` 会同时丢掉总开关关闭的列表和单条未启用的描边。现在的循环不会。
2. 居中应按 `size * scale / 2` 外扩。位置缺失应按外部全宽计。内部记 0。现在这两种都是 0。

XS 这张文件两条都是外部，较大的一条仍是 `8 × 138.8888676961263% = 11.111109px`。修好后这个数必须不变，已有 XS 前片用例继续通过。

先加会失败的检查，覆盖总开关关闭、居中、缺位置、内部。再改函数。不要放宽 `test_psd_contour_regression` 里前片 V 口和圆角的断言。

验证后写下退出码和用例数：

`.venv\Scripts\python.exe -m unittest tests.test_auto_psd tests.test_psd_contour_regression`
