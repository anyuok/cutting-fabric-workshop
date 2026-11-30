你在仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2` 工作。用中文写结论。技术标识保留英文。先读：

- `AGENTS.md`
- `PLUGIN_AI.md`
- `agent/rules/`
- `docs/02-设计/线条流畅度问题与两步方案-2026-11-30.md`
- `docs/07-计划/插件实现任务板-v0.1.md` 里的「当前执行」和 P-09

本次只修二维 PSD 一键裁片的线条流畅度，也就是问题说明里的 L1、L2。不要提交 git，不要 `git add`。不要把 P-09 或任何任务标成「完成」。

## 问题

用户 2026-11-30 确认：二维 PSD 的裁片方向大致能识别，线条流畅度不好。直边截图上，透明底外侧的笔直边缘是一串蓝色锚点，点跟着像素台阶走。曲线也不顺。

轮廓到钢笔的代码在 `src/plugin-service/app/curve_fit.py` 的 `contour_path`、`_span_segments`、`_simplify`。PSD 读取在 `src/plugin-service/app/psd_import.py`。

`tests/test_pattern_notches.py` 里的 `test_stair_edge_collapses_instead_of_dense_jogs` 和 `test_tall_raster_stair_stays_one_straight_edge` 只覆盖合成台阶。它们通过，不能说明用户的真实直边已经修好。

## 做法

1. 先用问题说明第 3 节的真实二维 PSD 复现直边台阶。文件不在本机就停下来问路径，不要用合成图代替。
2. 只改让这条真实直边收成直线、弧线变顺所需要的拟合代码。优先 `curve_fit.py`。不要顺手改导出排料、缝份、布纹线、刀口、页面布局。
3. 先补或收紧一条能失败的检查，再改拟合。检查要钉住「直边锚点不沿台阶排列」。不要放宽现有像素阈值来让旧测试变绿。
4. 跑问题说明第 3 节的 unittest。真实 PSD 那条如果跳过，结果里写明跳过，不能写成已通过。
5. 回复里给出：改了哪个函数、真实 PSD 的路径、直边改前改后的锚点情况、命令和退出结果。修不好就写还差什么，不要改口说方向问题已解决。

## 禁止

- 不实现第二步：不接上传效果图的部位裁剪，不调用 SAM、Semantic-SAM、PartGLEE，不搬权重，不改 ADR-0001。
- 不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`。
- 不新增毫米公差，不写「零偏差」。
- 不启动长期服务，不安装新依赖，除非现有测试因缺包无法运行；缺包就停下说明，不要改验收标准。
- 不把参考目录 `e:\anyu_work\new_pattern-workshop\pattern-workshop` 和 `e:\Nine_Cats\tailoring-clothes-plugin` 里的代码再抄进来。

## 收尾时要留下的后续计划

代码改完后，在回复末尾用几行写后续，不要另开实现：

- 若本次修改后真实 PSD 直边或曲线仍不达标：下一步是钢笔裁片路线增强，在已识别轮廓上把路径优化到可交付生产。不要改去做效果图。
- 第一步后半：线条被用户接受、达到可交付生产后，再做 P-09 里的缝份虚线、布纹线和刀口。
- 第二步：上传效果图的部位裁剪，单独开任务，输入类型与 PSD 分开。
- 这次没有验证到的边或文件，列成未完成，不并进「已修好」。
