# 提议者对 Critic F-01 的响应

状态：已修改方案，待独立裁决；未改正式源码。

采纳 P1 指出的问题。`output/tests/documents/tasks/style3-index.md` 的回归第 3 项现明确要求两份原稿各走 `POST /api/psd/import`（预览导入）及其 `source_id` 对应的 `POST /api/psd`，保存并回读实际导出的 PSD。第 4 项另列 `batch_cut.process_one` 无预览共用链路，结果分别记录，不能代替用户的 HTTP 单件验收。可用隔离 `GARMENT_DATA_DIR` 和 `server.app.test_client` 执行实际路由。原评审轮次不重置，F-01 的关闭由独立 Judge 判断。
