# 事实源与文档规则

## 事实源顺序

1. 平台仓库 `seasonOne/contracts/` 与 `src/db/migrations/`（最终事实源）；
2. 本仓库 `contracts/platform/`（带 commit pin 的只读快照）；
3. 本仓库 `manifest.yaml` / `contracts/openapi.yaml` / `contracts/writeback.schema.json`；
4. 设计文档与 PRD（叙述，不是字段级事实源）。

冲突时按上面的顺序裁决。**文档与 schema 冲突，以 schema 为准。**

## 不复制结论

- 不在多份文档里手抄同一份字段表/枚举/错误码；
- 需要引用时写路径与章节，例如「见 `contracts/platform/manifest.schema.json#/properties/services`」；
- 发布材料里的接口/权限/数据说明必须与本仓库契约一致，改了契约要同步材料。

## 契约变更顺序

1. 先确认平台契约是否已支持；
2. 平台不支持 → 回平台仓库改 `contracts/`，走平台流程；
3. 平台支持但插件未声明 → 改本仓库 `manifest.yaml`；
4. `npm run validate:manifest`；
5. 再改代码/测试/文档。

## 禁止

- 手改 `contracts/platform/`；
- 自造 manifest 字段；
- 把平台文档整段复制进插件仓库；
- 用会议纪要/聊天结论替代契约。
