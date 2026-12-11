# C端插件接口对接说明

日期：2026-12-09。生产环境：`https://app.jomalls.com`。

本文依据当前接口契约与实现整理。接口已部署测试环境，但完整有效登录及购买权益矩阵尚未全部验收。“订阅已过期”的独立原因和中文提示仍在修复，不能视为已发布。

## 1. 通用约定

- JSON 请求使用 `Content-Type: application/json`。
- `pluginId` 为商城插件的正整数数字 ID，不是 `plugin-listing` 等插件编码。
- `deviceType` 枚举：`macos`、`windows`。
- 返回时间为 ISO 8601 格式，客户端按实际返回时间判断期限。
- 专用令牌是不透明字符串，不按 JWT 解码；仅用于本文的专用会话接口，不作为平台 JWT 或 ERP 员工令牌调用其他业务接口。
- 凭据应保存在操作系统安全存储中，不写日志。以下账号、ID、时间均为示例。

## 2. 专用登录

`POST /api/v1/auth/client/login`

```json
{
  "pluginId": 123,
  "tenantName": "租户名称",
  "account": "登录账号",
  "password": "登录密码",
  "deviceType": "windows"
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| pluginId | 是 | 插件数字 ID |
| tenantName | 是 | 租户名称 |
| account | 是 | 登录账号 |
| password | 是 | 登录密码 |
| deviceType | 否 | macos/windows；目前仅记录登录设备类型，不参与设备绑定 |

服务端先验证身份，再校验可信租户对指定插件的当前有效购买/开通权益。未购买、停用、退订、真实期限过期不得签发专用凭据；免费及按量权益按各自权威规则处理。

成功返回 HTTP 200，响应直接为 JSON 对象：

```json
{
  "pluginId": 123,
  "tenantId": 10,
  "userId": "user-example",
  "installId": 456,
  "cycleNo": 1,
  "accessToken": "<accessToken>",
  "refreshToken": "<refreshToken>",
  "expiresAt": "2026-12-09T03:00:00Z",
  "sessionExpiresAt": "2026-12-10T03:00:00Z"
}
```

`expiresAt` 为访问令牌期限，`sessionExpiresAt` 为会话绝对期限。示例时间不代表固定有效时长。

## 3. 回验登录与当前权益

`POST /api/v1/auth/client/verify`

```http
Authorization: Bearer <accessToken>
Content-Type: application/json
```

```json
{ "pluginId": 123 }
```

成功 HTTP 200：

```json
{
  "pluginId": 123,
  "tenantId": 10,
  "userId": "user-example",
  "installId": 456,
  "cycleNo": 1,
  "expiresAt": "2026-12-09T03:00:00Z"
}
```

服务端实时检查当前权益。回验不签发新令牌，令牌不可跨插件使用。

## 4. 刷新令牌

`POST /api/v1/auth/client/refresh`

```http
Content-Type: application/json
Idempotency-Key: <本次刷新请求的唯一UUID>
```

```json
{
  "pluginId": 123,
  "refreshToken": "<refreshToken>"
}
```

成功 HTTP 200，响应字段与登录相同。刷新会重新检查当前权益，并轮换令牌。

- 客户端串行执行刷新，成功后替换保存两枚新令牌。
- 同一次操作的网络重试沿用同一个 `Idempotency-Key`；新的刷新操作使用新键。
- 权益失效或会话绝对期限到期后，不能靠刷新继续使用。

## 5. 退出登录

`DELETE /api/v1/auth/client/session`

```http
Authorization: Bearer <accessToken>
Content-Type: application/json
Idempotency-Key: <本次退出请求的唯一UUID>
```

```json
{ "pluginId": 123 }
```

成功返回 HTTP 204，无响应体。客户端清除本地令牌。

## 6. 查询对应设备的最新版本

`GET /api/v1/market/plugins/{pluginId}/latest-version?deviceType=windows`

示例：

```http
GET https://app.jomalls.com/api/v1/market/plugins/123/latest-version?deviceType=windows
```

此接口公开只读，不要求登录或购买。`deviceType` 必填，仅允许 macos/windows。

成功 HTTP 200：

```json
{
  "pluginId": 123,
  "businessVersion": "1.0.0",
  "deviceType": "windows",
  "downloadUrl": "https://downloads.example.com/plugin/1.0.0/setup.exe",
  "releasedAt": "2026-12-09T01:00:00Z"
}
```

- 按返回的 `businessVersion` 与客户端当前版本比较。
- 点击下载时，将 `downloadUrl` 交给浏览器打开，按普通链接下载。
- 缺少/未知设备类型返回 HTTP 400。
- 无可下载版本或对应端未配置返回 HTTP 404、`DOWNLOAD_NOT_AVAILABLE`，不借用另一端 URL。
- 查询元数据成功不代表有登录或业务使用权限；专用登录仍校验购买权益。

## 7. 错误处理

| HTTP 状态 | 客户端处理 |
| --- | --- |
| 400 | 检查插件、设备类型及其他请求参数 |
| 401 | 凭据或会话失效；根据当前流程刷新或重新登录，避免无限重试 |
| 403 | 插件权益不可用，停止使用并展示服务端提示 |
| 404 | 版本接口无可用下载，展示对应提示 |
| 429 | 登录尝试频繁，稍后重试 |
| 503 | 依赖服务暂不可用，稍后重试，不当作成功 |

当前已部署专用登录的权益拒绝可能使用通用 `PLUGIN_PERMISSION_DENIED` 提示。新增 `ENTITLEMENT_EXPIRED` 原因及“订阅已过期”中文提示正在修复，发布后需更新本说明并核验实际响应；现阶段不要依赖该新增原因已存在。

## 8. 建议接入顺序

1. 固定本客户端的插件数字 ID，收集租户名称、账号和密码。
2. 调用专用登录，安全保存返回的令牌与期限。
3. 在需要验证授权时调用 verify，以服务端实时权益结果为准。
4. 访问令牌临近过期时串行刷新；刷新失败后按响应进入重新登录或权益提示流程。
5. 检查更新时携带真实 deviceType 查询最新版本，用户确认后通过浏览器下载。
6. 用户退出时调用 session 删除接口并清除本地凭据。

## 9. 当前验证限制

已完成测试环境部署及基础 HTTP/页面检查。完整已购有效登录、订阅过期、停用退订、跨租户、刷新回验业务矩阵尚未全部验收，不以部署成功代替业务验收。
