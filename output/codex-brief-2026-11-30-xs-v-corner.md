XS 前片测试效果不好。V 口锚点太密，圆角停在黑边内侧，领口上方多出两个点。不要宣称线条问题已解决，不要把 P-09 标成完成，不要 `git add`，不要改 `reviews/`，不要改任务板状态。不要停、不要重启 8765。

仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2`。先读 `AGENTS.md`、`PLUGIN_AI.md`、`agent/rules/`、`docs/02-设计/线条流畅度问题与两步方案-2026-11-30.md`。只修这张 XS 前片上用户指出的三处，不重开已关闭的 F-01、F-02。

解释器 `src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下执行。路径含空格和中文，只用 Python `Path(r'...')` 打开。文件打不开就停下，不要换合成图，也不要改 `PSD_AUTO_SOURCE` 的默认 2XL。

## 文件

未制作，识别输入：

`e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\未制作\XS.psd`

约 14.1 MB，文档 6299×5015。像素裁片在 `组 1`。改代码前先重新读效果，对不上就停下：

- `组 1` 主开关开着，缩放约 138.8888676961263%。两条描边都启用，位置都是外部：大小 3 和 8。
- `组 2` 也有外部描边，大小 2，同一缩放。文字层在这组，不要拿它当裁片。
- 像素层都没有矢量蒙版，也没有自己的描边。`前片-XS` 是像素层。

已制作，只作对照，不要改这个文件，也不要把它的锚点抄进结果：

`e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\已制作\XS.psd`

里面的好钢笔在组的矢量蒙版上，不在像素层 `前片-XS` 上。用包围盒对上前片那一条，只比较领口 V 和圆角这一带的疏密，不要整条路径逐点对齐。

用户截图：

- `C:\Users\EDY\.cursor\projects\e-Nine-Cats-tailoring-clothes-plugin-v2\assets\image-df0e5d42-fd0f-47fb-af8d-5f41f4045f1c.png`：`前片-XS` 领口上方多了两个锚点。
- `C:\Users\EDY\.cursor\projects\e-Nine-Cats-tailoring-clothes-plugin-v2\assets\image-17619099-e484-428f-b8cc-42365cf7f451.png`：测试。V 口两边点很密，尖端挤成一堆。
- `C:\Users\EDY\.cursor\projects\e-Nine-Cats-tailoring-clothes-plugin-v2\assets\image-fb8d02ce-4c79-48ec-896c-ea5dfe3b5586.png`：生产。同一处 V，边是疏的，尖是一个角。
- `C:\Users\EDY\.cursor\projects\e-Nine-Cats-tailoring-clothes-plugin-v2\assets\image-3df83247-e0c1-46ab-8a2a-fba4078048a5.png`：红框里的圆角。钢笔在粗黑边内侧，没有贴外沿。

## 不要改回去

- `_simplify` 未闭合仍是 `_polyline_keep(max_err=.85)`。直边门 `bulge<=.85` 不要放宽。
- 没有描边外推时，`align_outer_ink` 仍贴 1px 外黑边的外沿。2XL、3XL 已有检查、外轮廓 IoU、`path_boundary_error` 的 2.5、`path_outward_error` 的现有上限，都不放宽。
- 内孔不要外推。刀口不要描成缺口。外凸窄条的真实角要留着。

## 做法

识别只拟合白片的不透明外形，不要把描边栅格化进轮廓。两条边一起找，就会在内沿和外沿之间跳，斜边变成一串点。

拟合完成后，只把外轮廓推到可见黑边的外沿。内孔不动。

1. 先量，再改。用和页面相同的 `read_regions` 取 `前片-XS`。写下：锚点总数；领口最深那个内凹尖角的坐标；尖角两侧到下一处真拐弯之间的锚点数和平均间距；离这个尖角 20px 以外、间距小于 15px 的锚点对数；圆角处外黑像素（合成后的描边外沿，不是白片边缘）到钢笔的 p95；白片边缘到钢笔的距离。对不上用户描述就停下，把量到的写进回复。
2. 外推距离以合成后的黑带外沿为准，不要写死 11px。`组 1` 有两条外部描边。先判断它们是各自从白片边往外画、外沿取较大的那条，还是叠加上去。用合成像素或描边宽度量，把判断和像素数写进回复。钢笔要落在这条外沿靠透明区的一侧。
3. 加现在会失败的检查，跑一次，把失败留在回复里。放在单独的 XS 用例，文件不在则跳过。不要塞进只认 2XL 的 `setUpClass`，不要改 2XL、3XL 的阈值。钉住 `前片-XS`：
   - 领口 V 的尖还在，是一个角，手柄与锚点重合。尖端 20px 内锚点不超过 3 个。
   - V 的两条斜边，去掉尖端 20px 之后，平均锚距至少 40px，并且不能有一串间距小于 15px 的点。这是图 2 和图 3 的差别。
   - 图 4 那种外圆角：外黑边靠透明区的点到钢笔中心线 p95 ≤ 1px。这些点到白片边缘的距离要明显大于到钢笔的距离，避免钢笔仍贴在黑边内侧。
   - 领口上方那两个不在轮廓上的点要消失。外轮廓每个锚点到「白片边缘再外推到黑边外沿」的偏差不超过 2px。超出的锚点数为 0。
4. 然后只改让这三条通过的拟合和外推。斜边能收成一条弦就收成一条弦，真角和圆角留着。外推之后不要再把点加密。不要为了贴外沿把 V 尖修圆，也不要把圆角切进白区。

## 禁止

- 不做缝份、布纹、刀口、效果图，不调用 SAM、Semantic-SAM、PartGLEE。
- 不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`、`reviews/`、任务板状态。
- 不把 P-09 标成完成或待验证。不 `git add`，不提交。
- 不安装新依赖。不重启服务。不改已制作 PSD。

## 证据

在 `src\plugin-service` 下执行，写下退出码、用例数、是否跳过：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

写明改了哪个函数。XS 用例被跳过就不能写成通过。回复里给改前改后：V 两侧锚点数和平均间距、圆角外沿 p95、领口多余锚点数。
