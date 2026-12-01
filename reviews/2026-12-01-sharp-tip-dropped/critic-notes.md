# 攻击者说明 · sharp-tip-dropped · R1（2026-12-01）

角色：独立 Critic（`critic-independent-sharp-tip-2026-12-01`）。产物：`critic.json`（8 条：P1×2、P2×6）。
本次未改 `src/`、任务板、既有 `reviews/`，未 `git add`；临时脚本全部在 `output/critic-sharp-tip-*.py/.json/.log`。

## 验证环境

`cd src/plugin-service && ./.venv/Scripts/python.exe ...`；基线单测 `Ran 51 / OK`（43.893s），作为回归对照。

## 7 维度逐项覆盖

### 1. 生产链路角点归属（对应攻击方向 1）

独立脚本 `output/critic-sharp-tip-chain-2026-12-01.py` 对 `前片-XS`、目标尖角 (1117,626) 逐阶段量测：

| 阶段 | 轮廓点 | `_sharp_corners` | fold 命中 | 结果角点 | 最近角点 | 到目标距离 |
| --- | --- | --- | --- | --- | --- | --- |
| prepared/raw | 11831 | 33（collapse 后） | 4 | 25 | (1134,626) | 17.0px（原始轮廓 (1114,628)=3.61px；未桥接 sharp (1114,631)=5.83px） |
| bridged（生产） | 11619 | 13 | **0** | 13 | (987,153) | 490.54px；最终锚点 (1120.42,580)=46.13px |

像素证据：`prepared[626,1117]=0 → bridged[626,1117]=255`；目标附近 pocket bbox (1113,617,21,14)、area 184，被 bridge 填平。
四组合锚点/目标距离：bridge=1,drop=1 → 83 / 46.13px；bridge=1,drop=0 → 83 / 46.13px；bridge=0,drop=1 → 94 / 17.0px；bridge=0,drop=0 → 123 / 3.61px。
结论：提案 §0.2 的数字与本次独立复现**一致**；证据包 `diagnosis...md:40` 的"fold 步删除"只在未桥接轮廓上成立，已记为 F-08（不否定提案，要求证据包同步）。

### 2. 2XL hem fold 必然性与"不可分辨"（方向 2）

`output/critic-sharp-tip-2xl-2026-12-01.py`：

- 2XL 前片 fold 顶点 (642,3033)/(2166,3035)：flank 636.2/1510、1510/636.2，mouth 9.0/9.06，depth 21.0/20.21，符号与 XS 同为正，`outside@p2=0.0`；**pockets=[]**。
- XS 4 个真尖角：pocket area=184、nearCorners=4、flank 内弦 17.5–22.0、外侧 386–899。
- 因此"fold 顶点几何同构"成立，但"不可分辨"过度：pocket 存在性已可分辨这两类（F-03）。
- fold ON 到 hem 折尖距离 21.21/19.1px；fold OFF 为 0.0/0.0px，hem bulge 均为 16.58px。"必删"仅由 `test_psd_contour_regression.py:356-361` 约定。

### 3. notch_mask 签名传播、兼容与更简方案（方向 3）

- 调用点：`psd_import.py:183,191,202`；`curve_fit.py:637,650,657,670`；测试 `test_auto_psd.py`、`test_pattern_notches.py`、`test_psd_contour_regression.py` 共 51 处均为旧签名，新参数追加末尾 → **向后兼容本身成立**；无 mock 这些函数（`grep mock/patch` 只命中其他模块）。
- 缺口：`prepare_pattern_alpha` 三条提前返回（511/513/519）仍返回 2 值，三值解包实测 `ValueError`（F-05）；合并拼版 crop 与 `outer_offset>0` 的 pad 未纳入对齐（F-06）。
- 更简方案（未验证有效性）：`_merged_piece_alphas` 已按连通域切片，可在 `prepare_pattern_alpha` 内部把"墨帽缺口"直接标记为保留区域（单参数传给 bridge/fold），无需把 notch_mask 透传到 `snap_outlying_anchors`；或从 `raw_alpha` 与 `result` 的差集在 mask_paths 内局部计算。提议未论证为何必须 4 函数签名改动。

### 4. protected_tips 判据反例（方向 4，已构造成功）

`output/critic-sharp-tip-overprotect-2026-12-01.py` 在 2XL 上找到 3 个满足全部判据的反例：

| 折尖 | pocket area | nearCorners | 120px 弦长 | notch_px_dilated |
| --- | --- | --- | --- | --- |
| (345,948) | 174 | 4 | 87.1 / 98.2 | 0 |
| (1453,475) | 175 | 4 | 93.6 / 95.7 | 0 |
| (1338,475) | 175 | 4 | 106.3 / 65.8 | 0 |

notch_mask 膨胀 9x9 后交集为 0 → 来源信息**无法排除**这些反例。忠实全链路模拟（`critic-sharp-tip-faithful-2026-12-01.py`，含 edge-clip 守卫）：2XL 前片锚点 82→105，袋布中 91→192、袋布里 91→178、下摆 40→4；51 项测试 4 失败（F-01）。

### 5. 验收阈值可证伪性与证据等级（方向 5）

- Q3.1 可证伪：`proposer-sharp-tip-baseline-2026-12-01.py` 输出 a2p max/gt3，基线为 max 21.213/gt3=217；忠实模拟的 a2p max=2.0/gt3=0（clusters=[]）。
- 但带 notch_mask 的方案**未实现、未运行**：`grep -rn notch_mask src/plugin-service --include=*.py` 0 命中；proposer.json open_questions 明说未达标。证据等级 = 设计 + 有偏差的 monkey-patch 负面原型，不是已验证方案（F-07）。
- 负面原型 v2 漏抄 `curve_fit.py:574-578` 的 edge-clip 守卫（prototype-v2:51-55），其 a2p p95=14.036/gt3=2964/两处新 cluster 不能作为"纯几何放宽不可采纳"的干净证据（F-04）。

### 6. 近邻合并与尖角恢复冲突（方向 6）

`critic-sharp-tip-merge-2026-12-01.py`：恢复 5 个尖角后，`_sharp_corners(bridged)` 到 5 个 apex 的距离均为 0.0、`within2=5` → 提案 §Q4 "is_corner 自动包含新尖角"这一子结论**成立**；但 `test_front_v_is_sparse_and_pen_hugs_white_alpha_edge` 在 `test_psd_contour_regression.py:191` 失败：`close_pairs=8 != 0`。即保留合并并不足以避免尖边上的近邻点对，Q4 的充分性结论错误（F-02）。

### 7. 门禁命令与产物格式（方向 7）

`contracts/review-findings.schema.json` 必填 8 字段全部提供；`scripts/adversarial-review.mjs:31-52` 校验 role/identity/reviewId/findings/status 均通过。门禁命令：
`node scripts/adversarial-review.mjs --critic reviews/2026-12-01-sharp-tip-dropped/critic.json --out output/critic-sharp-tip-gate-check-2026-12-01.md`
（`--out` 避免在被评审目录生成 report.md；结果见文末。）

## 未验证项（明确列出）

1. 54MB 拼版 `a9a4d8a6ad49465981e2a98c1a24f0db.psd` 未逐片跑 Q3.6；F-01 的 2XL 反例来自另一份 24MB 生产样本，不能替代拼版逐片量测。
2. 真正的 `return_notch_mask=True` 实现及 notch_mask 传参未运行（src 未改）；所有模拟均为 monkeypatch，可能与实际实现细节有差异。
3. 视觉截图级对比（用户截图中的绿线/黑描边）本次未重做，F-02/F-03 均为数值与测试断言证据。
4. `accepted_risk` 需人工签字字段未提供，故未使用该状态。
5. 未执行 Judge 轮次与第 2 轮复核；本报告仅 R1。

## 门禁结果

见 `output/critic-sharp-tip-gate-check-2026-12-01.md`（由脚本生成，未写入被评审目录）。
