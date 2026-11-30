- 改动文件：
  - [contracts/openapi.yaml](E:/Nine_Cats/tailoring-clothes-plugin-v2/contracts/openapi.yaml)：删除占位 `/items` 与 `Item`，新增 6 个最小写接口及资源契约。
  - [业务设计方案-v0.1.md](E:/Nine_Cats/tailoring-clothes-plugin-v2/docs/02-设计/业务设计方案-v0.1.md)：补充用例、主流程、异常、幂等和副作用。
  - [插件实现任务板-v0.1.md](E:/Nine_Cats/tailoring-clothes-plugin-v2/docs/07-计划/插件实现任务板-v0.1.md)：P-02 改为“待验证”，更新 P-01/P-02 证据并登记 Q6–Q8。
  - `manifest.yaml` 经核对无需修改：权限仍为 `pattern:read`、`pattern:write`；`externalCalls`、`writeback`、`pluginData` 均未启用，`aiCapabilities.exposed` 仍为 `false`。

- 契约覆盖：
  - PSD/效果图原件使用 multipart `binary` 上传并保留输入类型；非法、过大或不可解析时不产生确认结果。
  - 光栅选区与可编辑闭合路径分为不同资源和接口。
  - 只有显式确认接口能改变可导出结果。
  - 相邻部位通过 `sharedEdgeId` 共用同一条边；质量检查覆盖闭合、曲线连续、直线段、角点、节点数和未共用边。
  - 候选不可用时允许保存手工选区和路径，且不覆盖确认快照。
  - 导出目标为裁片排料图，由程序生成缝份虚线、布纹线和刀口。
  - 所有写接口声明 `Idempotency-Key` 语义。
  - 仅使用平台已有错误码，覆盖 400、401、403、404、409、428；401/403/428 明确要求原样返回平台，不得吞掉或自行跳登录。

- 故意未写入契约：
  - 模型推理、训练、微调、权重、候选器具体调用和自动应用接口。
  - `/api/segment`、base64 图片体、本地文件路径和 Python 实现。
  - 新权限、角色、EAG method、回写字段、插件表和平台字段。
  - 毫米公差或“零偏差”标准。
  - 技术栈、ADR、发布材料及评审 PASS 报告。

- 新增待确认项：
  - `TODO:Q6:待确认`：并发编辑与确认的锁粒度。
  - `TODO:Q7:待确认`：幂等记录保留时长、可重试范围和重试上限。
  - `TODO:Q8:待确认`：原件及各类产物的存储介质和生命周期。

- 验证：
  - `npm run validate:manifest`：退出码 `0`，通过。
  - OpenAPI YAML 解析：通过，共 6 个路径。
  - `git diff --check`：通过。
  - 未执行独立评审，因此 P-01、P-02 均保持“待验证”。
  - 未执行 `git add` 或 git 提交。