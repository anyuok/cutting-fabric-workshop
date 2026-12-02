# 提议者对 7 条 finding 的逐条回应（2026-12-01）

角色：提议者 Proposer。本文只陈述接受/修正与可运行证据，不自我定级，不写“通过/完成”。
证据脚本（全部只读 src、只写 output/）：
- `output/proposer-r2-verify-2026-12-01.py` → `output/proposer-r2-verify-2026-12-01.json`
- `output/proposer-r2-local-xs-check-2026-12-01.py` → `output/proposer-r2-local-xs-check-2026-12-01.json`

---

## F-01（P1，接受并修正主因判定）

**接受**：原稿把 C（用户打开旧文件）写成主因是过度推断。`critic-notes.md:20-31` 的逐列量测显示蓝线相对黑带在 x=240 位于外侧上方 6–8px，而 x=320/360 位于内侧 4–19px，确为符号翻转；旧文件整体外推约 11px、全程贴黑带不能解释这种局部跨角。原稿也未做截图像素与候选 PSD 的坐标级一一对应。

**重判**：C 降为待验证假设，不再驱动修复顺序。主因重判为 **A + B 组合**：
- A：V 尖 4 组 3–4px 零手柄近邻点对（60/61、63/64、64/65、65/66）客观存在，构成局部折线；
- B：描边沿矢量蒙版重绘，把 A 的局部跨角放大为可见的“超出”，其视觉贡献未在本机验证。

**本方可验证的证据与边界**：
- `proposer-r2-verify-2026-12-01.json` → `D_screenshot_blobs`：redbox1 蓝色连通域面积 2391/1235/1091，redbox2 为 1776/718/686；普通锚点块约 400–718。约 2 倍面积的合并块与新文件 `near_tip_close_pairs_lt8px=4` 一致，旧文件为 0（`D_near_pair_evidence`）。
- 边界：截图只是局部视野且锚点重叠，无法完成唯一相似变换配准；没有用户所开文件的时间戳/大小/来源。因此**不宣称 C 必假，也不再用 C 作为修复前提**。用户重新导出与 PS 复核仅作验证动作，不承担解释责任。

**收敛点**：主因从“单一 C”改为“A+B 组合，C 未验证”；修复顺序改为先交付 A 的可实施改动，B 的视觉贡献列入门禁阻塞项。

---

## F-02（P1，接受并修正算法）

**接受两处错误**：
1. turn 数值错误：实测 `63->64->65 = +0.8887`、`64->65->66 = +0.8858`（`A_turns`），原稿写的 −0.986 / 0.985 不成立。
2. 真角误判：真角是 **61（turn 0.3539）与 63（turn 0.3285）**；64/65 不是真角。原稿“64 必须保留”自述错误。

**修正后算法**（已逐字运行，`B_merge_trace`/`B_true_corners_preserved`/`B_lt8px_pairs`/`C_escape`）：
- 移除 64、65；保留 59/60/61/62/63/66（真角 61、63 均在）；
- 锚点 83→81；
- <8px 点对只剩 60/61 的 3.162px（1 组）；
- bridged 与 raw 白片采样 escape max 均为 0.0px。

修正代码（实施到 `curve_fit.py` 时，把 `true_corner_xy` 换成 `_sharp_corners(raw)` 的坐标集合，2px 容差匹配，避免 segment 与 corner 索引映射歧义）：

```python
def merge_adjacent_zero_handle_pairs(segments, true_corner_xy, outside=None,
                                     min_gap=8., max_out=1., corner_tol=2.):
    """合并两个连续零手柄短段；只减点，不重拟合。真角显式排除。"""
    segs = [tuple(np.asarray(s, float)) for s in segments]
    corners = [np.asarray(p, float) for p in true_corner_xy]
    for _ in range(len(segs)):
        n = len(segs)
        did = False
        for i, seg in enumerate(segs):
            a, b, c, d = seg
            nxt = segs[(i + 1) % n]
            removed = nxt[0]                       # 合并后消失的锚点
            if any(np.linalg.norm(removed - p) <= corner_tol for p in corners):
                continue                           # 真角，永不合并
            flat_cur = (np.linalg.norm(b - a) <= 1e-6 and
                        np.linalg.norm(c - d) <= 1e-6)
            flat_nxt = (np.linalg.norm(nxt[1] - nxt[0]) <= 1e-6 and
                        np.linalg.norm(nxt[2] - nxt[3]) <= 1e-6)
            if not (flat_cur and flat_nxt and
                    float(np.linalg.norm(d - a)) <= min_gap):
                continue
            e = nxt[3]
            turn = float(_unit(d - a) @ _unit(e - removed))
            if turn < 0.5:                         # 第二道真角闸门
                continue
            merged = (a, a.copy(), e.copy(), e.copy())
            if outside is not None and _segment_escapes(outside, *merged, max_out=max_out):
                continue
            segs[i:i + 2] = [merged]
            did = True
            break
        if not did:
            break
    return segs
```

调用点：`curve_fit.py:462 segments=_drop_terminal_corner_stubs(segments)` 之后，`mask is not None` 时传入 `true_corner_xy=[p for _, p in sharp]`、`max_out=max_out`。`_unit` 与 `_segment_escapes` 已在同模块。

**收敛点**：真角集合改为 {61,63}；算法新增显式排除；原自述“83→82、64 保留”撤销，改为“83→81、61/63 保留”。

---

## F-03（P2，给出兼容规格）

**接受冲突的前提**：原稿把 60px 窗口的 `<8px<=1` 与既有测试的窗口混同，造成互斥表述。

**兼容规格**（同一本地样本、同一尖心 [1341.5,1492.5]，见 `proposer-r2-local-xs-check-2026-12-01.json`）：
- 断言一（保留原样，不放宽）：距尖 ≤20px（图层局部原始像素）窗口内，`<15px` 点对 = 0。实测 0。
- 断言二（新增）：距尖 ≤60px 窗口内，`<8px` 点对 ≤1。当前实测 4，合并后 1。
- 两个断言的窗口半径与间距阈值均不同，互不替代；坐标单位统一为图层局部原始像素，窗口中心取 V 尖锚点 62。
- 不修改 `test_psd_contour_regression.py:175-191` 的既有断言；只新增独立断言与真角保留断言。

**收敛点**：原断言不动，新断言独立；当前样本新断言为 4，须由 F-02 合并后降为 1 才达标。

---

## F-04（P2，交付可实施修复）

**接受**：用户诉求是“研究探讨解决”，原稿以“请用户重新导出”为主要交付不充分。

**交付的最小修复（可作为后续任务书）**：
1. `src/plugin-service/app/curve_fit.py`：在 `:291` 后新增上述 `merge_adjacent_zero_handle_pairs`。
2. `src/plugin-service/app/curve_fit.py:462` 后新增调用（仅 `mask is not None` 时）。
3. `src/plugin-service/tests/test_psd_contour_regression.py`：新增 V 尖 60px 窗口 `<8px<=1`、真角 61/63 保留（turn<0.5）、曲线到白片 `max<=3px/gt3=0` 三条断言；既有 `:175-191` 保持不变。
4. `src/plugin-service/tests/test_pattern_notches.py`：新增合成反例——真角两侧各 3px 近邻、夹角 100°–130° 时不得合并（攻击者 E 段场景）。

**回滚判据**（任一越界即回滚新增调用，保留原断言）：
- 真角 61 或 63 不在路径中；
- V 尖窗口曲线到白片 `max>3px` 或 `gt3>0`；
- 前片锚点数 >90 或闭环误差 >0.0005px；
- 任一既有测试失败。

**可复现命令**：
```bash
cd /e/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service
./.venv/Scripts/python.exe ../../output/proposer-r2-verify-2026-12-01.py
./.venv/Scripts/python.exe ../../output/proposer-r2-local-xs-check-2026-12-01.py
```

**收敛点**：从“候选建议”改为“含目标文件、完整代码、测试与回滚判据的可实施切片”；本提议者不改 src/，实施与独立评审按门禁执行。

---

## F-05（P2，补两态证据并改写结论）

**接受**：原稿排除 B 缺当前代码两态证据。

**已补做**：`proposer-r2-verify-2026-12-01.py` 的 E 段用当前代码 `read_regions` + `annotate_psd` 生成带矢量蒙版的 ON 态 PSD，再把组 1/组 2 三条 Stroke 的 `enab` 置 False 生成 OFF 态；两态文件为 `output/proposer-r2-two-state-on/off-2026-12-01.psd`。结果（`E_two_state`）：
- 两态均有矢量蒙版，前片 83/83 锚点；
- `max_anchor_abs_diff = 0.0`；
- `strokes_before` 为 OUTSIDE 3 / 8 / 2，enabled=true。

**结论修正**：
- “识别路径受描边开关影响”被本机证据证伪；
- “PS 打开后描边沿矢量蒙版重绘是否仍让用户看到超出”本机无 Photoshop，无法渲染，明确标注**未验证**，并列为门禁阻塞项（需用户或独立会话在 PS 中复核）。原稿“B 机制存在但非主因”的表述撤销。

**收敛点**：B 从“排除”改为“识别侧已证伪、视觉侧未验证且阻塞”。

---

## F-06（P2，修正为可执行命令）

**接受**：`PSD_AUTO_SOURCE` 只控制 `test_psd_contour_regression.py:13` 的 `SOURCE`，`:15` 的 `SOURCE_XS` 是硬编码，原命令无法指向本地样本。

**替代命令**（本次实际运行成功）：
```bash
cd /e/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service
./.venv/Scripts/python.exe ../../output/proposer-r2-local-xs-check-2026-12-01.py
```
该脚本直接 `read_regions(SRC)` 指向 `9788416154274cecb6efe8d5fdaa70dd.psd`，输出 `assertion_data` 与全部量测值，不依赖硬编码 `SOURCE_XS`。原 JSON 与 md 中的 `PSD_AUTO_SOURCE=...` 命令撤销。

**收敛点**：本地样本验证从“无效命令”改为“可 CI 复现脚本”。

---

## F-07（P2，门禁格式）

**接受**：原 `output/proposer-spike-overshoot-2026-12-01.json` 顶层无 `reviewId/role/identity/findings`，不能作为 `--proposer` 参数。

**修正**：本目录 `proposer.json` 按 `scripts/adversarial-review.mjs:31-52` 的格式编写，顶层含 `reviewId=review-spike-overshoot-2026-12-01`、`role=proposer`、`identity=proposer-spike-overshoot-2026-12-01`、`findings` 数组，每条含 `id/ruleId/severity/file/line/claim/evidence/status/response/changedFiles`。

**实跑**：
```bash
cd /e/Nine_Cats/tailoring-clothes-plugin-v2
node scripts/adversarial-review.mjs \
  --critic reviews/2026-12-01-spike-overshoot/critic.json \
  --proposer reviews/2026-12-01-spike-overshoot/proposer.json \
  --out output/critic-spike-r2-gate.txt
```
输出 `[BLOCK]`、exit=1（无 `exit=2` 格式错误）；blocking 为 F-01/F-02 两条 P1，原因仅是 Critic 文件状态仍为 open，需第 2 轮独立复核，本提议者不代裁决。

原 `output/proposer-spike-overshoot-2026-12-01.json` 保留为方案摘要，不再作为 `--proposer` 传入。

---

## 门禁与开放项

- 独立对抗评审：第 2 轮仅复核上述修正，提议者不兼任 Critic/Judge。
- P-09 不标完成；不改 `src/`、任务板、`reviews/` 中 critic 文件；不 `git add`。
- PS 视觉复核（B 的视觉贡献、C 的用户文件身份）为阻塞项，未验证前不得写成结论。
- 仍待确认：截图与候选 PSD 的坐标级配准、用户所开文件来源、是否允许合并真角（本方案禁止）。
