# F-05 修复最终复核（独立 Critic，2026-11-30）

身份字段沿用 `critic.json` 的 `critic-independent-v2-2026-11-30`；本轮按要求以 `critic-final-2026-11-30` 作为 F-05 的 `verifiedBy`。
范围：F-05 修复、用户授权下的 F-01/F-06/F-07 风险接受。只改 `critic.json` 的 status 与新增字段，`claim/severity/repro` 未动；未改 src/、任务板、`reviews/2026-11-30-stroke-outset/`，未 git add。

## 状态变更

| ID | 原状态 | 现状态 | 依据 |
|---|---|---|---|
| F-05 | open | **fixed** | 绕向过滤实施有效，合成孔路径坐标不变；`verifiedBy=critic-final-2026-11-30` |
| F-01 | open | **accepted_risk** | 用户显式授权接受左袖 1 个 4px 采样；四字段已补齐 |
| F-06 | open | **accepted_risk** | 未发现 eps=2.0 真角覆盖的等效断言；按用户授权接受；四字段已补齐 |
| F-07 | open | **accepted_risk** | 用户显式授权接受旧 stroke-outset 两条 P1；四字段已补齐 |

其余 8 条维持第 2 轮 fixed。`status=open` 计数：**0**。

## F-05 修复审查与复现

### git diff
- `curve_fit.py` 新增：`ring=np.asarray(nodes,dtype=np.float32)[:,:2].copy().reshape(-1,1,2)`；`if cv2.contourArea(ring,oriented=True)>0: result.append(...); continue`。注释说明 OpenCV 外环顺时针（负有向面积）、孔逆时针（正），只 snap 外环。
- `test_pattern_notches.py` 新增 `test_snap_leaves_hole_paths_untouched`：构造 300×400 矩形 + 半径 40 圆孔，`mask_paths` 得 2 path，按 signed area 分出 outer/hole，断言 snap 后 hole 路径逐结点相等；三条既有 snap 测试改为顺时针外环输入。

### 实跑命令与数字
1. 全量测试：`cd src/plugin-service && ./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches tests.test_psd_contour_regression`
   - `Ran 51 tests`、`OK`、退出码 **0**。
2. 合成孔复现：`output/critic-final-hole-repro-2026-11-30.py`
   - 圆孔：`paths 2 signed areas [-32800.0, 2487.2] outer 1 holes 1 hole unchanged? True snapped count 0`；孔锚点 `[106.0,72.0] -> [106.0,72.0]`。
   - 方孔：`signed areas [-32800.0, 5052.0]`，`hole unchanged? True snapped count 0`；孔锚点 `[79.0,60.0] -> [79.0,60.0]`。
   - 外轮廓仍会 snap（人为外移 4 锚点 10px）：`snapped 4`，外锚点 `(5,10)->(15,20)`，孔仍不变。
3. 真实 PSD 含孔扫描：`output/critic-final-alpha-holes-all-2026-11-30.py` 扫描本地 **17 个 PSD** 全部 alpha 层，按 `mask_paths` 同一孔门槛（面积≥max(16,parent×0.0005)、min(w,h)≥6）检查，**全部 holed []**。因此“在真实含孔 PSD 上量测”在当前样本上不可执行；不能据真实 PSD 宣称验证，F-05 的关闭依据是合成确定性输入 + 代码审查 + 51 项测试。

## F-01 / F-06 / F-07 接受风险记录

- F-01：`output/critic-impl-measure-2026-11-30.json` 仍显示左袖曲线级 `max=4.123, gt3=1`、原始 alpha 锚点 `p95=4.133/6.389`；bridged 锚点级 p95≤1、>3px=0，前片/贴布/后片曲线级达标。按用户授权接受，`mitigation`/`rollbackPlan` 按授权原文写入。
- F-06：`test_psd_contour_regression.py:175-191` 有 V 尖稀疏与零手柄断言，`:234-250` 有 document-frame 白片边界锚点 p95≤3，文件另有 3XL/前片真角测试（`:289-318,:353-372,:429-474`）；但没有对 XS 四片 `approxPolyDP(eps=2.0)` 真角的覆盖断言。实测真角 71/50/58 中仅 21/13/14 在锚点 3px 内，贴布 4/4。等效覆盖不成立，按用户授权走 accepted_risk。
- F-07：`git diff -- reviews/2026-11-30-stroke-outset/critic.json` 为空，:12/:24 仍 `status: open`；按用户授权写 accepted_risk，不代改旧评审。

## 门禁

命令：

```
node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach-v2/critic.json --out output/final-gate.md
```

- 退出码：**1**，输出 `[BLOCK]`，报告结论“**BLOCK**（1 条 P0/P1 未关闭）”，统计 `P0 0 · P1 7 · P2 5 · P3 0`。
- 唯一阻塞项：F-05。原因不是修复无效，而是门禁脚本 `scripts/adversarial-review.mjs:91` 把 `status=fixed && verifiedBy !== critic.identity` 视为待复核；本文件 `identity=critic-independent-v2-2026-11-30`，而用户要求 `verifiedBy=critic-final-2026-11-30`，两者字符串不等。
- 未为通过而改 status；按指令保留了指定的 `verifiedBy`。若要门禁转 PASS，需人工裁决把 `critic.identity` 统一为 `critic-final-2026-11-30`，或把 F-05 的 `verifiedBy` 改为当前 identity——两者均超出本轮“只改 status 和新增字段”的授权，故未执行。

## 未验证项

1. 真实含孔 PSD 不存在于本地样本（17 个 PSD 全扫描为空），孔路径行为只由合成输入验证。
2. 新增孔测试的末条断言 `all(any(... for node in before) for point in points)` 在本样本中因 `points=[]` 为空真；真正有效性来自前一条 `after[0]==before` 断言，末条断言本身未覆盖非空场景。
3. 未验证 Photoshop 导出回读闭环；F-01 的 4.123px 残差按用户授权接受，未在真实生产图上复测。
4. F-06 的用户真角真值（34/28/34）仍未落地为断言；accepted_risk 的回滚计划依赖后续发现真角丢失时恢复评审。
5. 门禁因 `verifiedBy`/`identity` 字符串不一致仍 BLOCK；该格式决策需人工处理。
