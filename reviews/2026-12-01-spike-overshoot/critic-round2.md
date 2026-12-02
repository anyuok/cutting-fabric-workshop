# Critic 第 2 轮复核 · 2026-12-01 尖角描点凸出

角色：攻击者 Critic（独立会话）。范围：仅复核第 1 轮 F-01..F-07 的未关闭项，不开新战场。

## 一、逐条结论

| ID | 级别 | 第2轮状态 | 理由（证据） |
|---|---|---|---|
| F-01 | P1 | **fixed** | 提议者接受过度推断：C 降为待验证假设，不再驱动修复顺序；主因重判为 A+B。本次复核接受 `critic-notes.md:20-31` 的符号翻转量测（该量测由本 Critic 第1轮给出，未被反驳），并核对 `proposer-r2-verify-2026-12-01.json` 的 `D_screenshot_blobs`：redbox1 面积 2391/1235/1091、redbox2 1776/718/686，普通块约 400–718；`D_near_pair_evidence` 新文件 4 组 <8px 点对、旧文件 0 组。提议者明确承认无法完成唯一坐标级配准、无用户文件来源，因此不再宣称 C 必假也不再用 C 作修复前提——这正是第1轮 suggestion 的“未完成匹配前 C 只能记为待验证假设”。过度推断已撤销。 |
| F-02 | P1 | **fixed** | 提议者接受两处错误并给出修正。我的独立复核（`output/critic-r2-verify-2026-12-01.py`）确认：<br>① `A_turns` 复算 63→64→65=+0.8887、64→65→66=+0.8858，原 -0.986/0.985 错误；真角在 61(0.3539)/63(0.3285)。<br>② `sharp` 坐标系修正后，`_sharp_corners(raw)` 确有角点 [1379,1492] 与 [1304,1493]，距 61/63 锚点 1.0px/1.414px，均在 2px 容差内——修正函数的显式真角排除有效。<br>③ 逐字运行 proposer-response.md §F-02 交付函数：移除 64/65，存活 59/60/61/62/63/66，`delivered_true_corners_preserved={61:true,63:true}`，与提议者 `B_merge_trace` 一致；`C_escape` bridged/raw max=0.0、gt1=0。原“64 必须保留”自述已撤销。 |
| F-03 | P2 | **fixed** | 提议者给出兼容规格：原 20px/<15px=0 断言不放宽，新增独立 60px/<8px≤1 断言，窗口半径与阈值均不同，不构成互斥。我复跑 `proposer-r2-local-xs-check-2026-12-01.py`，JSON 实测同一本地样本同一尖心 [1341.5,1492.5]：20px 窗口 <15px 点对=0，60px 窗口 <8px 点对=4（合并后 1）。当前新断言未达标（4>1）已由提议者明示，并由 F-02 修正后降为 1 满足。语义冲突解除。 |
| F-04 | P2 | **fixed** | 提议者交付可实施切片：目标文件/行号（curve_fit.py:291 后新增函数、:462 后调用）、完整函数代码、三条新断言、合成反例测试、回滚判据（真角丢失/outside>3px/锚点>90/闭环>0.0005px/既有测试失败）。我实际运行两个 r2 脚本均成功退出，代码可复现。“仅请用户重新导出”已改为“交付修复+门禁实施”。 |
| F-05 | P2 | **fixed** | 提议者补做当前代码两态样本。我的独立复核确认 `proposer-r2-two-state-on/off-2026-12-01.psd` 真实存在、均有矢量蒙版、前片 83/83 锚点、`max_abs_diff=0.0`；描边确实被切换（ON 三条 enabled=true，OFF 三条 enabled=false，size 3/8/2、OUTSIDE 不变）。提议者同时撤销“B 机制存在但非主因”，把 PS 视觉复核明确标为**未验证且阻塞**。第1轮 suggestion 的三项（两态样本、PS 阻塞、明确未验证）均满足。<br>注：两态实验是在路径写入后切换描边标志，严格证明的是“导出 PSD 的路径不随描边开关改变”，不是“识别侧完全不读描边”；此点不改变 F-05 的收敛，但 PS 视觉仍未验证，继续保持阻塞。 |
| F-06 | P2 | **fixed** | 原无效命令已撤销，改为 `proposer-r2-local-xs-check-2026-12-01.py`。我实际运行成功，JSON `source=src\plugin-service\local_data\psd-sources\9788416154274cecb6efe8d5fdaa70dd.psd`，输出 `assertion_data`，`tip_local_xy=[1341.5,1492.5]`，不依赖硬编码 `SOURCE_XS`。本地样本验证已可 CI 复现。 |
| F-07 | P2 | **fixed** | 新 `proposer.json` 顶层含 reviewId/role=proposer/identity/findings，每条含 REQUIRED 字段；与 critic identity 不同。本次门禁以 `--proposer reviews/.../proposer.json` 实跑，无 exit=2 格式错误（见二）。原 output 摘要不再作为 --proposer 传入。 |

结论：7 条 **fixed**，0 条 open。未改任何 finding 的 claim / severity / repro；仅改 `status: open → fixed` 并保留 `verifiedBy=critic-independent-spike-2026-12-01`。

## 二、实际运行的命令

```bash
# 提议者 r2 证据脚本复现
cd /e/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service
./.venv/Scripts/python.exe ../../output/proposer-r2-verify-2026-12-01.py          # OK
./.venv/Scripts/python.exe ../../output/proposer-r2-local-xs-check-2026-12-01.py  # OK

# Critic 独立复核（修正函数 + _sharp_corners 真角 + 两态描边开关）
./.venv/Scripts/python.exe ../../output/critic-r2-verify-2026-12-01.py

# 门禁（题目指定命令）
cd /e/Nine_Cats/tailoring-clothes-plugin-v2
node scripts/adversarial-review.mjs \
  --critic reviews/2026-12-01-spike-overshoot/critic.json \
  --proposer reviews/2026-12-01-spike-overshoot/proposer.json \
  --out reviews/2026-12-01-spike-overshoot/report.md
```

复核期间我的 `critic-r2-verify` 脚本初版把 `_sharp_corners` 的 topil 坐标误当 work 坐标二次换算，已更正并重跑；上文数字取自更正后结果（`output/critic-r2-verify-2026-12-01.json`）。

## 三、门禁结果

- 命令退出码：**0**。
- 输出：`[PASS] ...\reviews\2026-12-01-spike-overshoot\report.md`。
- report 结论：**PASS（无未关闭的 P0/P1）**，阻塞项：无。
- 统计：P0 0 · P1 2 · P2 5 · P3 0；7 条均显示 `fixed（已复核）`。
- 7 条 fixed 均带 `verifiedBy=critic-independent-spike-2026-12-01`，未触发 mjs:91 的待复核判定。

## 四、仍未验证（非本轮 finding，保持阻塞提示）

- PS 实际渲染：本机无 Photoshop，无法验证“描边沿矢量蒙版重绘是否仍让用户看到蓝线超出”；提议者已标为未验证且列入门禁阻塞项。
- 截图与候选 PSD 的唯一坐标级配准、用户所开文件时间戳/大小/来源：仍缺；C 仅作待验证假设。
- 修正函数尚未写入 `src/`；本轮只复核证据与规格，实施与独立评审按门禁另走。
- 复核期间观察到 `git status --short src/` 出现 `src/plugin-service/README.md`、`src/plugin-web/README.md` 两条改动（mtime 09:17:36），非本评审产生；我未触碰也未回退这些文件。
