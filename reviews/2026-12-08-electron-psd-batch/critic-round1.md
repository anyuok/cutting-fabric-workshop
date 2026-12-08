# Critic 第 1 轮 · Electron 本机 PSD 批量与单件提速

结论：**不通过**。未关闭 P0 为 0，未关闭 P1 为 1。只依据工作区 `feat/electron-psd-batch-perf`（基线 `4268cb8`）的 diff 与本机探测，不采用提议者自述。

## P0

无。

## P1

| ID | 位置 | 问题 |
| --- | --- | --- |
| F-01 | `desktop/electron/lib/batch-cut.js:377` | `batch:start` 接受 `../<源目录名>/file.psd`。折叠后的源路径仍在所选目录内，Python 却把输出解析到源文件自身。`O_EXCL` 不覆盖已有文件，但会在源目录创建「名字 (1).psd」。正常扫描不会生成这种 relative；插件页可直接调用 IPC。 |

## 其余

- **F-02 P2** `piece_gallery.js:27`：大图列表缩略图用 ≤512px overlay，却按原图像素裁切，缩略图被清空。画布描边仍在。
- **F-03 P2** `batch-cut.js:232`：未固定 UTF-8。桌面启动时中文路径和中文错误在进度里乱码；退出码 0 且没有 `result` 时仍标已保存。
- **F-04 P2** `batch_cut.py:150`：回读不比对锚点，同名同数量的错误路径会发布成功。
- **F-05 P3 advisory** `batch_cut.py:213`：源摘要检查在发布之后。没有证据表明当前导出会改写源文件。

已核对且未单独立项：IPC 限定主窗口与本机 http；并发为 1；`read_regions(include_preview=True)` 仍是单件默认；打包脚本使用 `--console`；目录扫描不跟随 junction（实测 `walkPsdFiles` 得到空列表）。`待保存` 被写成常量 `0`，本流水线没有单独的待保存状态，未记为缺陷。
