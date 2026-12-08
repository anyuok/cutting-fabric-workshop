# Critic 第 2 轮 · Electron 本机 PSD 批量与单件提速

结论：**P0/P1 已关闭**。只复核第 1 轮未关闭项，没有新开条目。未发现第 1 轮漏掉的 P0/P1。

## P0 / P1

无未关闭项。

| ID | 状态 | 复核 |
| --- | --- | --- |
| F-01 P1 | fixed | `safeRelativeInside` 把 `../<源目录名>/...` 折叠成目录内相对路径。`process_one` 对带 `..` 的 relative 直接拒绝。本机单测 `batch-cut.test.cjs` 通过，Python 对 `../inbox/a.psd` 返回「拒绝：非法相对路径」。 |

## 仍开放

- **F-02 P2** `piece_gallery.js:19`：懒加载裁片走路径探图。`#000` 铺底使 alpha 恒为 255，随后又优先读 alpha，每片缩略图都变成整图，而不是该裁片。第 1 轮「大图缩略图被清掉」的坐标错误已不在这条路径上。

## 已关闭的其余项

- **F-03 P2** fixed。spawn 设置 `PYTHONIOENCODING=utf-8` 与 `PYTHONUTF8=1`。退出码 0 且没有成功 result 时记为裁片失败。本机探测中文 JSON 按 UTF-8 解析为 `上衣/S.psd`。
- **F-04 P2** fixed。回读比对 `node_counts` 与 `anchors`，且在发布前执行。`test_batch_cut.py` 5 项通过。
- **F-05 P3** fixed。源摘要检查移到 `publish_with_rename_guard` 之前。

Windows 上 `/foo.psd` 不是 absolute，早期 `..` 检查挡不住；解析后的路径不在工具制作内，`relative_to` 在 `mkdir` 之前会拒绝。这仍属于 F-01 的收口，不另立条目。
