你在仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2` 工作。用中文写结论。技术标识保留英文。先读 `AGENTS.md`、`PLUGIN_AI.md`、`agent/rules/`、`agent/skills/plugin-contract-first/SKILL.md`。

本次任务是 P-02 的契约草案：把已经关闭的需求结论写进插件契约。不要提交 git，不要 `git add`，不要改默认分支策略。不要把任何任务标成「完成」。不要选技术栈，不要在 `services/`、`src/` 写或改业务代码。不要采纳模型，不要新增 ADR。不要修改 `contracts/platform/`。不要修改下面两个参考目录：

- `e:\anyu_work\new_pattern-workshop\pattern-workshop`
- `e:\Nine_Cats\tailoring-clothes-plugin`

## 已关闭、必须落实的结论

来源：`docs/01-需求/PRD-v0.1.md`、`docs/01-需求/requirements.json`。Q2–Q5 已由用户于 2026-11-30 关闭。

- 上传 PSD 分层文件或服装效果图，系统保留输入类型。合法样例可进入后续流程；非法、过大或不可解析输入返回可定位错误，且不产生已确认结果。
- 候选是光栅掩码，钢笔是可编辑闭合路径。二者在数据和接口上必须分开。只有建模师显式确认才改变可导出的确认结果。
- 相邻部位的重合边界共用同一段钢笔。检查要能指出未共用的边。不设毫米公差，不写「零偏差」。
- 上传文件是未处理原件。缝份虚线、布纹线和刀口由程序生成。目标形态是裁片排料图，不是训练样本。
- 建模师与打版人员只是称谓差异。权限保持 `pattern:read` 与 `pattern:write`，不新增权限、角色、EAG method、回写字段或插件表。
- 候选失败、超时或未通过许可时，手工圈选和修边仍可继续，且不得覆盖原选区或已确认结果。
- 模型候选器具体调用、权重、微调和自动应用不在本次契约中定稿。`docs/01-需求/PRD-v0.1.md` 写明接口范围还要等模型基准与平台接入评审。本次不要添加模型推理、训练或调优接口。

## 要改的文件

1. `contracts/openapi.yaml`  
   删掉占位的 `GET /items` 与 `Item`。只定义表达上述结论所需的最小资源与写操作。写接口写明幂等语义。错误响应只引用 `contracts/platform/errors.json` 里已有的 `code` 与 HTTP 状态，至少覆盖校验失败、401 `SESSION_EXPIRED`、403 `PLUGIN_PERMISSION_DENIED`、428 `ERP_REAUTH_REQUIRED`、404 `RESOURCE_NOT_FOUND`、409 `IDEMPOTENCY_CONFLICT` 与 `STATE_CONFLICT`。401/403/428 必须原样返回给平台，响应描述里写明不得由插件吞掉或自行跳登录。不发明新的平台错误码。

2. `manifest.yaml`  
   只在现有接缝内做必要声明。权限数组保持 `pattern:read`、`pattern:write`。不要打开 `externalCalls`、`writeback`、`pluginData`、`aiCapabilities.exposed`。不要改插件 id、版本、capability code。菜单不写进 manifest。

3. `docs/02-设计/业务设计方案-v0.1.md`  
   用用例、主流程、异常、幂等和副作用描述上述行为。字段、状态枚举和错误码不要在本文再定义一份，改为指向 `contracts/openapi.yaml`。未决定的锁粒度、重试和存储写 `TODO:Qn:待确认`，不要猜。

4. `docs/07-计划/插件实现任务板-v0.1.md`  
   P-02 改为「待验证」。证据写改了哪些契约、跑了什么校验、独立评审未做。P-01 仍是「待验证」，补一句契约草案已按 Q2–Q5 修订、评审未做。新的 `TODO:Qn` 登记到待确认区。不要改 P-05、P-05A 的「完成」。

## 禁止

- 不把旧工坊的 `/api/segment`、base64 图片体、本地文件路径或 Python 实现写进契约。
- 不新增平台字段。契约表达不了的结论停在文档，并登记待确认，不要改 `contracts/platform/`。
- 不生成发布材料，不跑 Task 3 评审，不写 `reviews/` 的 PASS 报告。
- 路径质量只保留 PRD 已有检查项：闭合、曲线连续、直线段、角点、节点数、未共用边。不新增数值公差。

## 验证

改完后运行 `npm run validate:manifest`。失败就修契约到通过。不要启动服务，不要安装新依赖。

## 收尾

回复按条目列出：改了哪些文件、契约覆盖了哪几条已关闭结论、故意没写进契约的内容、新增的 `TODO:Qn`、`npm run validate:manifest` 的退出结果。不确定就写 `TODO:Qn:待确认` 并登记任务板，不要猜。
