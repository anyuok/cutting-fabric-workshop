---
name: adversarial-review
description: AI 与 AI 对抗性评审。用于让"提议者"产出方案或代码后，由上下文隔离的"攻击者"按清单挑错，再由"裁决者"只依据证据判定通过或返工。适用于 MR/PR 评审、需求实现验收、设计稿复核。
---

# 对抗性评审（Adversarial Review）

目标：把"我觉得可以"变成"有证据地通过"。禁止自我评审，禁止无证据的结论。

## 角色与上下文隔离

| 角色 | 职责 | 输入 | 禁止 |
| --- | --- | --- | --- |
| 提议者 Proposer | 产出方案/代码/变更说明 | 需求、契约、现有代码 | 给自己定级、给自己打分、冒充裁决 |
| 攻击者 Critic | 找缺陷并给出可验证证据 | 只给 diff、文件、契约、测试输出；**不给**提议者的自述与自评 | 泛泛而谈、编造行号、无证据定级 |
| 裁决者 Judge | 判定通过/返工 | diff + findings + 证据结果 | 引入新事实、替攻击者补分析 |

Critic 必须使用独立会话或独立模型；同一会话内先写实现再"自查"不算对抗。

## 评审维度（逐项过，不允许跳）

1. 正确性：主流程、空值/边界、异常路径、返回语义是否一致。
2. 数据与租户：缓存/查询键是否含租户与用户维度，是否存在跨租户、跨用户串数据。
3. 并发与一致性：缓存击穿/雪崩、幂等、重复提交、并发回源。
4. 契约：字段、错误码、分页游标、响应外层是否符合 `contracts/`。
5. 安全：鉴权、越权、敏感信息落日志、外部输入校验。
6. 兼容性：升级/回滚、旧数据、老客户端。
7. 可测试性：是否有能被 CI 复现的用例，失败时是否能定位。

## Finding 契约

每条必须是结构化记录，字段见 `contracts/review-findings.schema.json`：

```json
{
  "id": "F-01",
  "ruleId": "cache-key-tenant",
  "severity": "P0",
  "file": "src/plugin-listing-service/src/main/java/com/jomall/plugin/listing/cache/ShopCacheAside.java",
  "line": 64,
  "claim": "缓存键未包含 tenantId、userId 与 type，不同租户与不同类型共用同一键",
  "evidence": "buildCacheKey 只拼接 CACHE_PREFIX、tenantId、userId，调用处第 35 行传入 null,null,type",
  "repro": "用户 A 与用户 B 先后调用 get(\"TIKTOK\")，第二次直接命中第一次写入的列表",
  "suggestion": "键改为 prefix:tenantId:userId:type，并在调用链透传当前租户与用户",
  "status": "open"
}
```

硬规则：

- `evidence` 必须能落到文件行号、命令输出或测试名，三者之一。
- 没有证据的条目只能标 `P3` 且 `status: "advisory"`，不计入阻断。
- 同一 `file + line + ruleId` 视为同一条，多轮出现要更新 `status` 而不是新增。
- 严重级定义：P0 数据泄露/资金/不可用；P1 主流程错误或契约破坏；P2 边界与体验缺陷；P3 建议。

## 验收闸门

- 第 1 轮：Critic 全量扫描，Proposer 逐条回应（fixed / rejected + 理由）。
- 第 2 轮：Critic 只复核未关闭项，禁止开新战场；新增 P0/P1 必须说明为何第 1 轮漏掉。
- 通过条件：`P0`、`P1` 全部为 `fixed` 或 `accepted_risk`（后者需人工签字）。
- 两轮仍未收敛：升级人工裁决，AI 不再互评。
- 门禁命令：`node scripts/adversarial-review.mjs --critic <critic.json> [--proposer <proposer.json>]`，存在未关闭 P0/P1 时退出码为 1。

## 反作弊

- Critic 的提示词要写明"你的产出价值等于有效缺陷数，找不到必须写明验证过哪些维度"。
- 拒绝"建议加日志/加注释"类填充物凑数，P3 超过 10 条要人工抽查。
- Proposer 不得修改 findings 文件；一切状态更新由 Critic 复核后写回。
- 证据以确定性工具为准：单测、契约校验、静态检查优先于文字推理。

## 输出产物

- `reviews/<date>-<topic>/proposer.json`：变更说明与逐条回应。
- `reviews/<date>-<topic>/critic.json`：findings 列表。
- `reviews/<date>-<topic>/report.md`：由脚本生成，含结论、按严重级统计、阻塞项清单。
