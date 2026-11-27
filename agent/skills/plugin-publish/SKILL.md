---
name: plugin-publish
description: 按运营后台契约完成插件登记、版本校验、制品上传、CI、发布和上架；适用于技术栈已确定且制品已产出的阶段。
---

# 插件发布

## 前置

- 页面/API 形态、manifest 和技术选型已确认；
- manifest、OpenAPI、测试和十项材料一致；
- 实际制品可校验摘要与签名；没有某类 service 时不要求对应制品；
- 权限、EAG method、错误码、路由、条款和计费档位已登记。

## 顺序

1. 插件 ID 查重与登记；
2. manifest 校验；
3. 条款与计费档位；
4. 上传版本元数据、manifest、实际制品和签名；
5. 触发平台 CI 与五项闸门；
6. 发布唯一运行版本；
7. 上架商城；
8. 验证页面/API/Agent 能力中实际存在的部分。

接口路径和请求字段只读 `contracts/platform/openapi/ops-plugins.json`，不要从技能示例复制固定 payload。

## 边界

- 不因发布流程要求而指定项目使用某种语言、框架或包管理器；
- 不热改 manifest，不跳过签名和 CI；
- 不自动合并代码或执行未经授权的生产发布；
- 回滚应用版本不等于自动回滚数据。
