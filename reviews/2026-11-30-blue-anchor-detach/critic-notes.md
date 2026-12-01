# Critic 评审说明 · 2026-11-30 蓝色描点脱离（独立攻击者视角）

评审对象：`output/proposal-blue-anchors-2026-11-30.md`、`output/proposer-blue-anchors-2026-11-30.json`、`output/diagnosis-blue-anchors-2026-11-30.md`，以及 `src/plugin-service/app/{psd_import,curve_fit,psd_export,reference}.py`、`src/plugin-web/app/{main,interaction}.js`、`agent/skills/adversarial-review/SKILL.md`、`contracts/review-findings.schema.json`、`AGENTS.md`。所有数字均由本机只读命令重新取得，未采信提案自述结论。

## 逐维度覆盖

| 维度 | 结论 | 依据 |
|---|---|---|
| 1. 正确性 | 不适用？**适用**。F-01、F-02、F-07 | 提案用抽样量测否定诊断表；未跑自定证伪步骤即排除真实缺陷；"权威边界=alpha"与合成预览证据矛盾。闭环坐标无损本身已复核为真（见下）。 |
| 2. 数据与租户 | **不适用 + 理由**：提案只涉及本地 PSD 文件的像素/矢量路径处理，没有后端缓存、查询键、用户/租户上下文或跨请求数据存储，不存在租户/用户串数据面。`psd_import.py` 的输入是单一上传流（`read_regions(stream)`），无共享键。 |
| 3. 并发与一致性 | **不适用 + 理由**：提案没有引入缓存击穿、幂等键、并发回源或重复提交路径；导入/导出为单次同步调用。一致性仅体现为路径闭环，本轮已实测 p95 ≤0.00042px（见下），未发现不一致。 |
| 4. 契约 | **适用**。F-03、F-05 | 验收门禁命令与脚本/产物格式不一致；既有两条 open P1 未同步。AGENTS.md:32 与 SKILL.md:60 要求未关闭 P0/P1 不得进入下一步。 |
| 5. 安全 | **不适用 + 理由**：提案建议的变更只在 `psd_import.py` 内部新增像素量测候选，不新增外部输入面、鉴权、日志或外部调用；不改 `manifest.yaml`/`contracts/`；PSD 尺寸上限已有 `psd_import.py:143` 的 2 亿像素守卫。没有可定位的安全缺陷。 |
| 6. 兼容性 | **适用**。F-07（与 F-02 互补） | 效果开/关两态路径落点不同；提案自己承认 `outer_offset=0` 会从 1px 贴边退到约 11px 内缩（proposal:60），但没有把这一兼容性约束转成可验收的两态定义。未发现回滚/旧客户端方面的额外缺陷。 |
| 7. 可测试性 | **适用**。F-06 | 35 项单测与 11 项真实 PSD 回归测试都通过且不 skip，但提案新增测试无法捕获已复现的 document-frame 偏离。 |

## 验证过的数字与事实

| 项目 | 本轮命令 / 来源 | 结果 |
|---|---|---|
| 四个单测模块 | `./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches` | `Ran 35 tests ... OK`，退出码 0，与提案一致 |
| 真实 PSD 回归 | `./.venv/Scripts/python.exe -m unittest tests.test_psd_contour_regression -v` | `Ran 11 tests ... OK`，2XL/3XL/XS 样本均存在，未 skip，比提案要求更充分 |
| 工作图路径到深色 | `output/proposer-probe-2026-11-30.json` | 10/10 区域中位 1.0px、p95 ≤2.0px；`outer_stroke=11.1111`、`has_vector_mask=False` |
| 导出闭环坐标 | `output/proposer-measure-2026-11-30.json` | 10/10 区域最近锚点中位 0.00025–0.00031px、p95 ≤0.00042px；坐标无损结论成立 |
| 提案量测的抽样步长 | `output/critic-measure-compare-2026-11-30.py` | kNN 步长：门襟外 140、门襟垫 67、前片 233、右帽 73、右袖 252、左帽 77、后片 174、门襟里 140；贴布 1、左袖 2 |
| 带 padding 文档帧精确量测 | `output/critic-doc-frame-distance-2026-11-30.py` | 8 个区域中位 0.0px；贴布中位 10.815 / p95 108.675 / 24 点全 >3；左袖中位 10.05 / p95 10.77 / 106 点全 >3 |
| 未 padding 帧精确量测 | `output/critic-exact-distance-2026-11-30.py` | 精确复现诊断表 0 / 前片 p95 9.0 / 贴布 p95 98.6 / 左袖中位 10.0、p95 10.63；说明诊断表本身也低估（裁剪锚点） |
| 路径到 alpha 外沿 | `output/critic-alpha-distance-2026-11-30.py` | 10/10 区域中位 10.46–11.0px、p95 11.0–11.045px，与 `outer_stroke=11.1111` 同量级 |
| 墨带与 alpha 的几何关系 | `output/critic-psd-probe-2026-11-30.py`、`critic-ink-geometry-2026-11-30.py` | 所有纸样图层内部深色到 alpha 外沿中位 = 0.0px（1px 墨线贴在 alpha 边）；二维码图层 dark_inside 11573、贴二维码 5986；alpha 中不含描边效果（深色像素 `alpha>127` 比例 0.0） |
| 门禁脚本实测 | `node scripts/adversarial-review.mjs --critic output/critic-gate-probe-array.json --proposer output/proposer-blue-anchors-2026-11-30.json --out output/critic-gate-probe-a.md` | `[FAIL] 评审产物不合规` 多项，exit=2；`reviews/2026-11-30-blue-anchors/{critic,proposer}.json` 均不存在 |
| 仓库状态 | `git status --short`、`git diff --cached --stat`、任务板 P-09 行 | 暂存区为空，未 git add；P-09 仍"待开始"、证据"【待填】"；只有 `.gitignore` 被改（新增 `.venv/`），`src/` 与既有 `reviews/` 无改动 |
| 前端行号 | 逐行读取 `main.js`、`interaction.js` | 提案所述准确：`main.js:7`/`:14` 蓝色 `#6166e6`、`main.js:11` 白色 `#f9ffff`、`interaction.js:53` 绿色 `#217654`；三套叠线确有代码证据，`interaction.js:52` 的 `preview` 守卫也已确认。**此方向未发现缺陷** |

关于重点攻击方向的判断：

1. **"最可能来自旧服务/显示帧、缺原 PSD 待确认"**：不成立。本机可用同一份 `roundtrip-test.psd` 确定性复现"路径在 alpha 外沿约 11px"，结合 `psd_import.py:30` 的 `enabled=True` 可知效果关闭后路径即外露；这是可在本机闭环的路径，不应整段推给 TODO:Q1/Q2（F-02）。
2. **"权威边界是图层 alpha"**：在真实文件中，内部 1px 墨线恰在 alpha 外沿（距离中位 0.0），描边效果不进 alpha；"贴 alpha 外沿"只在效果关闭态等价于用户可见边界。效果开启态的正确性来自合成预览的 11px 墨带。两态不能用一个断言概括（F-07）。
3. **像素量测 offset 候选**：内部深色与 alpha 外沿重合，且二维码/贴布图层本身含大量深色，提案没有给出任何区分规则；误判会把路径推到内部标注上或再次外移，直接制造"脱离"（F-04）。
4. **导出坐标错误是否已排除**：坐标无损结论成立（闭环 p95 ≤0.00042px），但"偏离只是坐标系混用"不成立——带 padding 文档帧显示贴布/左袖全部锚点 >3px，且比诊断表更严重（F-01）。
5. **验收闭环**：不可执行（F-03）。
6. **前端叠线**：行号与代码证据均准确，无 finding。
7. **门禁声明**：与仓库状态一致（未改 src/、未改任务板、未 git add），但既有评审的两条 open P1 未同步，属于流程状态不一致（F-05）。

## 未验证项（明确列出，不据此定级）

- 用户截图对应的原始 PSD 与截取环境：用户未提供，无法把截图的 6.7px 与本机样本直接对齐；本机的"最近上传 PSD"是否就是截图文件无法确认。
- 真正执行"组描边 enabled=False 后重新合成"对照：`psd-tools` 不渲染图层效果，本机无法产出效果关闭后的 Photoshop 视觉帧；F-02 的结论来自同一 PSD 的确定性几何量测与代码路径推演，不是重新渲染后的像素对照。
- 在 Photoshop 中实际打开 `output/roundtrip-test.psd` 目视确认贴布/左袖是否脱离：本轮无 GUI 验证。
- 旧工坊进程 `E:\anyu_work\...\launch.py` 的实际端口与是否并存：未在本机确认。
- 提案建议的 offset 候选算法本身：提案未给算法，无法验证其稳定性；F-04 只指出规格缺失与其输入数据的反例风险。
- 既有两条 P1 的正式关闭：需要 Critic 复核后写回状态并补 report.md，本会话未修改既有 reviews。

## 产物与自检

- 本文件与 `critic.json` 写在 `reviews/2026-11-30-blue-anchor-detach/`；未写 `report.md`（由裁决者/脚本生成）。
- 临时脚本与量测 JSON 只写在 `output/`；未修改 `src/`、任务板、既有 `reviews/`，未 `git add`。
- 格式说明：`critic.json` 按本次任务要求写为 JSON 数组，每条 finding 使用 schema 的 `id/ruleId/severity/file/line/claim/evidence/repro/suggestion/status` 字段；但 `contracts/review-findings.schema.json` 与 `scripts/adversarial-review.mjs` 要求顶层对象（reviewId/role/identity/findings），此冲突本身记为 F-03。
