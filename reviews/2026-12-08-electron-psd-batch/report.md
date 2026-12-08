# 对抗性评审报告 · 2026-12-08-electron-psd-batch

- 裁决者：`judge-electron-psd-batch`
- 依据：`critic-round2.json`（对照 `critic-round1.json` 的同一组 id）、门禁输出、下列复跑命令。未采用提议者自述改写条目状态。
- 范围：Round 2 recheck of critic-round1 findings only. No new findings.
- 结论：**PASS**（无未关闭的 P0/P1）
- 剩余：P2 `F-02` 仍为 `open`
- 统计：P0 0 · P1 1 · P2 3 · P3 1

第 2 轮 findings 的 id 仍为 F-01 至 F-05，无新增条目。P0/P1 只有 F-01，`status` 为 `fixed`，`verifiedBy` 为 `critic-electron-psd-batch-r2`，与该文件 `identity` 相同。没有 `accepted_risk`。

## 阻塞项

无。

## 剩余非阻断

| ID | 级别 | 状态 | 位置 | 问题 |
| --- | --- | --- | --- | --- |
| F-02 | P2 | open | src/plugin-web/app/piece_gallery.js:19 | 第 1 轮的「按原图像素去裁 512px overlay」已不走懒加载主路径，但缩略图仍不是该裁片。懒加载裁片有 paths、mask 为 null，探图先用 #000 铺满（alpha 为 255）再画白路径；随后只要 alpha>0 就用 alpha，不用 R。结果整张探图都被当成选区，每片缩略图都是整图，而不是裁片轮廓。 |

## 已关闭

| ID | 级别 | 第 1 轮 | 第 2 轮 | 位置 |
| --- | --- | --- | --- | --- |
| F-01 | P1 | open | fixed（已复核） | desktop/electron/lib/batch-cut.js:387 |
| F-03 | P2 | open | fixed（已复核） | desktop/electron/lib/batch-cut.js:243 |
| F-04 | P2 | open | fixed（已复核） | src/plugin-service/app/batch_cut.py:158 |
| F-05 | P3 | advisory | fixed（已复核） | src/plugin-service/app/batch_cut.py:221 |

关闭理由以 `critic-round2.json` 各条 `claim` 为准。

## 复跑命令

工作目录：`.worktrees/feat-electron-psd-batch`。

| 命令 | 退出码 | 输出 |
| --- | --- | --- |
| `py -3 -m unittest discover -s output/tests/plugin-service -p test_batch_cut.py` | 0 | Ran 5 tests in 0.476s / OK |
| `node desktop/electron/scripts/batch-cut.test.cjs` | 0 | batch-cut.test.cjs OK |
| `npm run validate:manifest` | 0 | [OK] Manifest 通过：manifest.yaml；id=com.jomall.tailoring-clothes type=app version=0.1.0；services=2 permissions=pattern:read, pattern:write |
| `node scripts/adversarial-review.mjs --critic reviews/2026-12-08-electron-psd-batch/critic-round2.json` | 0 | [PASS] |

F-01 的 evidence 引用了 `batch-cut.test.cjs OK`，F-04 的 evidence 引用了 `Ran 5 tests OK`。本次复跑退出码与这两处引用一致。命令结果不新增、不改写 finding。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | desktop/electron/lib/batch-cut.js:387 | 第 1 轮的 ../<源目录名>/file.psd 写出源目录已关闭。startBatch 改存折叠后的相对路径；Python 拒绝带 .. 的 relative，并在创建目录之前要求输出落在工具制作之内。 | - |
| F-03 | P2 | fixed（已复核） | desktop/electron/lib/batch-cut.js:243 | 子进程已强制 UTF-8。没有解析到成功 result 时，退出码 0 不再标为已保存。 | - |
| F-04 | P2 | fixed（已复核） | src/plugin-service/app/batch_cut.py:158 | 回读现在比对每片的 node_counts 与 anchors。锚点不一致会在发布前抛错。 | - |
| F-02 | P2 | open | src/plugin-web/app/piece_gallery.js:19 | 第 1 轮的「按原图像素去裁 512px overlay」已不走懒加载主路径，但缩略图仍不是该裁片。懒加载裁片有 paths、mask 为 null，探图先用 #000 铺满（alpha 为 255）再画白路径；随后只要 alpha>0 就用 alpha，不用 R。结果整张探图都被当成选区，每片缩略图都是整图，而不是裁片轮廓。 | - |
| F-05 | P3 | fixed（已复核） | src/plugin-service/app/batch_cut.py:221 | 源摘要复核已移到发布之前。不一致时不会调用 publish_with_rename_guard，临时文件在 finally 中删除。 | - |

门禁只传入 `--critic`。`proposer.json` 没有按条目 id 的 `responses`，回应列为空。
