# 款式3 索引修复：独立代码攻击评审

**结论：本次单行修复未发现 P0/P1/P2/P3 finding。** 这是 Critic 的代码与证据检查，不代替 Judge 裁决，也不覆盖工作树其他历史几何改动或 P-09 F-01 BLOCK。

## 攻击面与证据

- `curve_fit.py:1177` 的 `_n` 来自前置路径循环；`1278` 的 `n=len(nodes)`、`1305` 的 `_arr` 来自 Stage A0 当前路径。`1306-1307` 以 `range(n)` 遍历并改为 `%n` 闭环，三者同源；未改其他循环、阈值或异常处理。单行差异见 `output/tests/documents/replies/style3-index-one-line.patch`。
- 两份只读原稿修前均在 `curve_fit.py:1307` 越界：2XL 当前 `n=45`、陈旧 `_n=48`；3XL 当前 `n=40`、陈旧 `_n=46`。见 `style3-index-before.log` 与 `style3-index-context.log`。
- 合成 `_n>n` 修前抛错、修后通过。`_n<n` 用运行时 trace 核对 Stage A0 的 `_b` 与当前 `_arr[(k+1)%n]`；修前具体错连 `[9,127]` 与应取 `[127,9]` 不等，修后两项通过。见 `style3-index-trace-before.log`、`style3-index-trace-after.log`。早期只比较最终路径的 `_n<n` 用例修前也通过，不计作失败先行证据。
- 单件实际 `POST /api/psd/import` 和 `POST /api/psd`：2XL、3XL 各 36 片，导出后 P-15 实物回读通过。批量 `process_one` 各 36 片，成品 SHA-256 分别与同尺寸 HTTP 成品一致。独立 PSD 解析：各 36 载体、46 闭环；2XL 2329 锚点/10 非零柄侧，3XL 2304/20，源层映射分别为 26+10。见 `style3-{2XL,3XL}-{http,batch}.log`、`style3-vector-audit.log`。
- 在干净 `d6d95c6` psalpha 基线上单独应用本次一行修复，款式2 原稿重新生成及回读的 PSD SHA-256 与既有 psalpha 成品逐字节相同。见 `style2-psalpha-indexfix.log`。受影响回归最终 25/25 通过，见 `style3-final-tests.log`。

按技能清单核对正确性、边界/异常、数据与租户、并发与一致性、契约、安全、兼容性及 CI 可复现性。本次修复不新增输入、持久化或外部调用，未见跨租户与并发面新增风险。旧错误下的单件 HTTP 失败由同一 `read_regions` 堆栈推断；保留的修前日志是直接导入调用，未单独记录修前 HTTP 响应，这不影响已复现的代码根因和修后真实入口验收。
