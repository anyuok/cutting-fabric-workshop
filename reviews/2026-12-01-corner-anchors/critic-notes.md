# Critic 逐维度验证记录（P-09 第六轮「拐角加点」）

- 评审身份：`critic-corner-anchors-2026-12-01`
- 评审对象：`src/plugin-service/app/curve_fit.py:866-979`、`src/plugin-service/app/psd_import.py:10/419/434`、`src/plugin-service/tests/test_psd_contour_regression.py:9/628-679`
- 正式 findings：`reviews/2026-12-01-corner-anchors/critic.json:10-107`，共 8 条（P1×1、P2×3、P3×4），全部 `status:"open"`
- 隔离约束：未读取 `reviews/2026-12-01-corner-anchors/change.md`、`proposer.json` 或任何提议者自述/自评；`output/_critic_geom4.py` I4 仅列目录并打印 `NOT read`。未修改 `src/`，未生成 `report.md`，未跑 `scripts/adversarial-review.mjs`，未 `git add` / commit。

---

## 1. 正确性（主流程 / 空值 / 边界 / 异常 / 返回语义）

**结论：发现缺陷。** 对应 `CRITIC-CORNER-001`（P1）、`003`（P2）、`004`（P2）、`006`（P3）、`007`（P3）。

### 1.1 主流程与生产链路

读取并核对：

- `curve_fit.py:866-979`：`reinforce_corner_anchors` 用 `white>0` 二值化、`np.pad(pad=8)`、`RETR_EXTERNAL` 取最大外轮廓、`_sharp_corners` 取角、`cv2.circle(..., int(corner_radius), ...)` 建 `corner_mask`、`distanceTransformWithLabels(..., DIST_LABEL_PIXEL)` 建边界 label、`connectedComponentsWithStats(exposed,8)` 找候选、`peak_out` 3.5px 护栏、`used_chords` 去重、降序 `nodes.insert(k+1,...)`。
- `psd_import.py:398-435`：生产链路为 `mask_paths → snap_outlying_anchors → _pull_anchors_to_white_alpha → _prune_redundant_anchors → reinforce_corner_anchors → _scale_paths/_offset_paths`。合并拼版分支 `:410-420`、单片分支 `:430-435` 都在剪枝后、`_scale_paths` 前调用，坐标仍在 alpha 自身像素帧，耦合顺序正确。
- 用户特别说明的 `_prune_redundant_anchors` / `_is_paper_pattern` / `_pull_anchors_to_white_alpha` 属前几轮既有改动，本记录不把它们列为本轮缺陷；仅确认 `:416/:433` 的调用顺序与新增函数 docstring `:878-879` 一致。

独立复跑 `regression.json`：

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_repro.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && if [ -f "output/_critic_repro.json" ]; then echo "=====REPRO JSON EXISTS=====" && cat output/_critic_repro.json; else echo "=====REPRO JSON NOT FOUND, re-run inline====="; fi
```

`output/_critic_repro.json:2-41` 输出：

```text
before pen_out_gt_1=297, pen_out_max=2.01, anchors=459, oriented_signs neg=10,pos=0,zero=0
after  pen_out_gt_1=338, pen_out_max=3.31, anchors=473, oriented_signs neg=10,pos=0,zero=0
```

`reviews/.../measure.json:7/16` 的 `corners_gt_3 26→0` 只量白片露在笔外的向内切；`regression.json:12/50` 的 `pen_out_max 2.01→3.31` 是向外鼓。`_critic_geom2.py G2` 实测 `path_outward_error(cut)=0.000`、`fixed=1.612`，采样最大外偏 `0.000→1.625`。`_critic_geom3.py H4` 确认新增测试块不含 `path_outward_error` / `pen_out` / `_sample_outside` 断言。按 `spec/生产文件验收标准-2026-12-01.md:24`「边角不超出」、`:40`「整条边贴住裁片本体」、`:7`/`:90` Q12 公差未定，独立判定为 P1 回归。

### 1.2 空值 / 极小图 / `np.pad` / `white` 类型

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom_probe.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom2.py" 2>&1
```

关键输出：

```text
E4 bool / uint8 0-255 / all_empty / 1x1 / 3x3 / 0x0 均 ok；cv2.circle 越界不抛异常；np.pad center (2,2)->(10,10)
G5 alpha_128 / alpha_1 / bool_of_>127 均 len 4 -> 5
```

结论：`np.pad` 后生产路径坐标 `+pad`、输出 `target-pad` 的换算正确；全空图、1×1、3×3、0×0 不抛异常；`cv2.circle` 半径 40 越界被 OpenCV 裁剪，不抛异常。但 `white>0`（`curve_fit.py:881`）与生成 path 的 `mask_paths/snap_outlying_anchors >127`（`:678`、`:725`）口径分裂：传入 1..127 的合法 0-255 alpha 会把半透明边缘算实心，见 `CRITIC-CORNER-005`。

### 1.3 `_sharp_corners` / `distanceTransformWithLabels` / `np.argmax`

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom_probe.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom3.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom4.py" 2>&1
```

关键输出：

```text
E2 labels.max==len(nonzero)? True；checked=495 mismatches=2；band-pixel self-map wrong=0/25
E3 trials=200 out-of-comp argmax=0
H5 label self-map mismatches=0
I1 checked(non-band)=2943 label-not-geometric-nearest=168 offband=0 max_extra_dist_px=1.547
```

结论：`labels` 与 `np.nonzero(band)` 的 `exs/eys` 一一对应可靠，band 像素自映射 0 错；`np.argmax(np.where(comp, dt, -1.))` 200 次随机试验没有返回 comp 外像素。未发现索引错位缺陷。但 `DIST_L2 + DIST_MASK_PRECISE` 的 label 是 DT 意义最近，不保证几何欧氏最近，最大额外 `1.547px`，锚点直接取 `exs[lab-1]/eys[lab-1]`（`curve_fit.py:908`），构成 `CRITIC-CORNER-007` 精度隐患。

### 1.4 `_sample_outside` / 3.5px 护栏 / hole 方向

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom_probe.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom4.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom5.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom7.py" 2>&1
```

关键输出：

```text
E5 _sample_outside 越界 -> 1000000000.0；out-of-frame endpoint peak_out -> 1e9，guard rejects=True
J4 _sample_outside at (145.6,50) -> 1000000000.000
H1 four tips: candidates=4，rej_peakout=4，bestk=[2,2,2,2]，inserted=0
E1 mask_paths path#0 orientedArea=-14000.0 / path#1 +962.0；test_hole +400.0
_repro.json oriented_signs neg=10,pos=0,zero=0
```

结论：`_sample_outside` 越界返回 `1e9` 会经 `peak_out` 让 3.5px 护栏拒绝候选；这是保守拒绝，不是「污染成误插入」。生产 `read_regions` 输出 10 条外轮廓 oriented area 全为负，`curve_fit.py:920` 的 `>0` 跳 hole 方向与生产一致；未发现方向反判缺陷。但 `_critic_mutants.py M2` 显示新增 hole 测试的 fixture 没有 exposed 区域，守卫从未触发，属于测试覆盖缺陷而非方向逻辑缺陷。

### 1.5 多轮插入 / `used_chords` / `sorted(pending, reverse=True)` / `max_inserts`

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom3.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom5.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom6.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom7.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom8.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_mutants.py" 2>&1
```

关键输出：

```text
H1 4 tips one chord: rounds=1/3/6 全部 +0，exposed_peak_after=6.00
H2 4 different chords: +1，min_gap=39.20，dup<0.5=0
H3 4 paths max_inserts=1 -> deltas [1,1,1,1] total=4；max_inserts 是 per-path
J1 4 comps peak=6.00，corner_mask 覆盖全部 exposed，final inserts=0
K1 exact unit-test shallow corner inserts 1
K2 4 big bumps exposed_peak=13.00，全部 +0（13>max_peak=8，属设计过滤）
M3 REAL r=1 +1 / r=3 +2；usedchord_off r=1 +3 / r=3 +3
L1 REAL r=1 +1 selfcross=0；REAL r=3 +2 selfcross=0；MULTI r=1 +3 selfcross=0
L2 sorted(pending,reverse=True) result ['A','x','B','C','y','z','D']
```

归因区分：H1/J1 的 4 个 6px 尖角先被 `_critic_geom7.py` 证实 `rej_peakout=4`、`peakouts=[4.74,5.0,4.74,5.0]`；`used_chords` 的漏插由 `_critic_mutants.py M3` 的浅角 fixture 单独证明。`sorted(pending, key=(k,t), reverse=True)` + `nodes.insert(k+1,...)` 在 L1/L2 未产生自交或索引错位；`max_inserts` 实测是每条 path，不是整片或整函数。缺陷是 `used_chords` 按 chord 索引 `k` 去重（`curve_fit.py:947/961/970`）导致共享长边多角漏插，以及 `rounds=3` 硬上限，见 `CRITIC-CORNER-003`。

### 1.6 `corner_mask` 与设计性桥接

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom5.py" 2>&1
```

关键输出：

```text
J3 两个角相距 30px，r=40 圆覆盖 x=10..120（110px）
```

`measure.json:152-163` 左袖-XS `corners_gt_1_5 1→5`、`max_corner_peak 2.0→2.24`、`mean 1.14→1.45` 同步恶化。`spec:28`「小缺口」、`:41`「片内孔」、任务板 Q14/Q18 尚未用样例裁决，而 `curve_fit.py:890-892` 用固定 40px 圆的并集单方面决定候选区，见 `CRITIC-CORNER-004`。

### 1.7 异常路径 / 返回语义

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom4.py" 2>&1
```

关键输出：

```text
I2 input paths unchanged? True；white unchanged? True；returned object is SAME as input paths? False
I3 all-empty white: returned[0] is input? True；hole branch no round；success branch rounds to 5dp
```

生产输入未被修改；但早退分支 `return paths`（`curve_fit.py:882/885/888/898`）返回输入别名，成功路径 `:978` 返回新对象并 `round(5)`，hole/短路径 `:915/:921` 不 round。三种返回形态不一致，见 `CRITIC-CORNER-006`。

---

## 2. 数据与租户

**结论：未发现缺陷。**

- 读取 `curve_fit.py:866-979`：函数只接收 `paths` 与 `white` 两个内存数组，内部只创建 `pb/corner_mask/band/outside/fill/dt/labels/result` 等局部数组；无数据库、缓存、租户字段、用户字段、持久化、跨请求状态。
- 读取 `psd_import.py:390-435`：调用传入的是当前图层 alpha 的 `opaque` 切片（`piece_white` / `crop_white`），没有跨文件或跨租户拼接。
- 复核命令 `git status --short` 与 `git diff --stat` 未见本轮新增数据模型、存储或租户相关文件。
- 没有缓存键、查询键、分页游标或跨用户数据复用，因此无越权/串数据路径。

---

## 3. 并发与一致性

**结论：发现 P3（`CRITIC-CORNER-006`），未发现并发缺陷。**

- 无全局状态、无模块级可变缓存、无线程/进程/锁、无 I/O；`_critic_geom4.py I2` 实测输入 `paths` 与 `white` 均未被修改。
- 无幂等/重复提交语义问题：函数是纯数组变换，重复调用结果由输入决定。
- 一致性缺陷仅在返回对象别名与 round 语义：早退时调用方若原地修改返回值会污染上游 `paths`；成功/hole/短路径的数值精度不一致。见 `critic.json:71-80`。

---

## 4. 契约

**结论：发现 P3（`CRITIC-CORNER-008`）；manifest / contracts / 既有 reviews 未改，与声明相符。**

实际命令：

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && git status --short && echo "=====DIFF STAT=====" && git diff --stat && echo "=====UNTRACKED in reviews=====" && git status --short reviews/2026-12-01-corner-anchors/ spec/ contracts/ manifest.yaml docs/ AGENTS.md agent/rules/ 2>/dev/null
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====TASKBOARD DIFF=====" && git diff -- "docs/07-计划/插件实现任务板-v0.1.md" && echo "=====requirements.json DIFF=====" && git diff -- "docs/01-需求/requirements.json" && echo "=====PRD DIFF=====" && git diff -- "docs/01-需求/PRD-v0.1.md" && echo "=====server.py DIFF=====" && git diff -- "src/plugin-service/server.py"
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====manifest=====" && cat manifest.yaml 2>/dev/null | head -80 && echo "=====contracts files=====" && ls -la contracts/ 2>/dev/null && echo "=====AGENTS.md=====" && head -60 AGENTS.md 2>/dev/null && echo "=====agent/rules=====" && ls agent/rules/
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====AGENTS rules=====" && grep -n "没有证据不算完成\|任务板必须写\|关键实现方案\|没有证据" AGENTS.md && echo "=====measure per-piece lines=====" && grep -n "左袖-XS\|左袖-2XL\|前片-2XL\|右袖-XS\|右袖-2XL" reviews/2026-12-01-corner-anchors/measure.json && echo "=====taskboard P-09/第五轮=====" && grep -n "第五轮\|P-09 |" "docs/07-计划/插件实现任务板-v0.1.md" | head && echo "=====spec lines=====" && grep -n "不能当作 P-09\|边角不超出\|Q12" spec/生产文件验收标准-2026-12-01.md | head
```

关键输出：

```text
git status：manifest.yaml、contracts/ 无改动；reviews/2026-12-01-corner-anchors/ 为 untracked；任务板 modified 但仅 Q12–Q18 与第五轮。
git diff 任务板：最新正文记录是 2026-12-01 第五轮（:13），P-09 状态仍「待验证」（:29），grep「第六轮/拐角/reinforce/corner」零命中。
AGENTS.md:31 没有证据不算完成：任务板必须写技术依据与验证证据。
AGENTS.md:32 所有…关键实现方案与代码变更，在采纳或完成前必须通过独立对抗性评审。
spec:7 本文不能当作 P-09 的完成线；:90 Q12 公差未定。
```

本轮新增 119 行核心算法 + 2 个生产调用点 + 3 个测试，并改变 `read_regions` 导出路径几何（`pen_out_max` 可测变化），但任务板未登记第六轮技术依据、双向证据与 3.5px 外弓护栏对应的 Q12 待裁决项；见 `critic.json:95-105`。未改 `requirements.json` / PRD 契约；`server.py` 的 AI cutline route 属其它改动，不纳入本轮。

---

## 5. 安全

**结论：未发现缺陷。**

- `reinforce_corner_anchors` 无文件读写、网络调用、子进程、`eval/exec`、反序列化、上传路径处理、权限判断或日志写入。
- `psd_import.py:10/419/434` 仅新增 import 与两个内存数组调用，未改鉴权、错误码、请求参数或外部输入校验。
- `manifest.yaml` 权限仍为 `pattern:read / pattern:write`；`contracts/` 未改；未暴露新 endpoint。
- 临时脚本中的 `exec` 仅用于 `output/_critic_mutants.py` 的 in-memory mutant，不进入 `src/`，不构成生产安全风险。
- 未发现敏感信息落日志、越权、注入或拒绝服务面。

---

## 6. 兼容性

**结论：发现 P3（`CRITIC-CORNER-005`）；TIF / flat pattern 链路未发现缺陷。**

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom2.py" 2>&1
```

关键输出：

```text
G5 alpha_128 / alpha_1 / bool_of_>127 均 len 4 -> 5
```

`curve_fit.py:881` 用 `>0`，而 `:678` / `:725` 用 `>127`；docstring `:877` 又称 `white` 是 `original layer alpha`。当前生产传入 `opaque=alpha>127` 的 bool 切片（`psd_import.py:398/411/431`），恰好不触发，但接口允许 0-255 时口径分裂。

TIF 链路复核：

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && grep -n "reinforce_corner_anchors" src/plugin-service/app/*.py src/plugin-service/server.py src/plugin-service/tests/*.py
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && sed -n '255,296p' src/plugin-service/server.py
```

输出：

```text
src/plugin-service/app/curve_fit.py:866 定义
src/plugin-service/app/psd_import.py:10 import、:419 合并拼版分支、:434 单片分支
test_psd_contour_regression.py:9 import、:656/:666/:676 调用
server.py:267 flat=detect_flat_pattern(preview)；server.py:288 read_regions(stream)
```

`flat_pattern.py:7-34` 的 `detect_flat_pattern` 返回 `Image.fromarray(alpha)` 与 `len(curves)`；`server.py:267` 命中 flat pattern 后直接 `jsonify(mask=..., mode='flat-pattern')`，不经 `read_regions` 的 alpha 分支。`reinforce_corner_anchors` 只在 `psd_import.py` 两处 alpha 分支调用，因此 TIF 链路不受影响。回滚只需移除两处调用与 import；无数据迁移或旧客户端协议变化。

---

## 7. 可测试性

**结论：发现 P1/P2（`CRITIC-CORNER-001`、`CRITIC-CORNER-002`）。**

3 个新增测试位于 `test_psd_contour_regression.py:628-679`，均为 hermetic：只构造内存 `np.zeros` / `cv2.rectangle` / `cv2.fillPoly`，不读 PSD、不启服务、不依赖外部文件。

实际命令：

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom_probe.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom2.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom3.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_mutants.py" 2>&1
```

关键输出：

```text
E7 baseline (0, [])；no-op fn -> (1,['test_corner_cut_gets_one_boundary_knot'])；blind-add fn -> 3 failures
G1 guard-disabled-equivalent (CW loop) len 4 -> 4
H4 CornerReinforcementTests contains 'path_outward_error': False, 'pen_out': False, '_sample_outside': False
M1 REAL failures []；guard_off / peakout_off / usedchord_off / maxpeak_off failures []（全部仍绿）
M2 REAL 与 guard_off 在 test_hole fixture 上都是 len 4 -> 4
M3 REAL r=1 +1 / r=3 +2；usedchord_off r=1 +3 / r=3 +3
M4 peakout_off 未改变 unit-test corner 的 path_outward_error=1.612
```

结论：

- `test_flat_piece_is_untouched`、`test_hole_loop_is_not_reinforced` 在 no-op mutant 下仍通过，只断言「没变」；后者甚至没有 exposed 区域，方向守卫零覆盖。
- 4 道核心护栏（hole 判定、3.5px `peak_out`、`used_chords`、`max_peak`）分别关闭后，3 个测试仍全绿。
- 测试只断言 `_exposed_peak <= 1.5`（向内切），没有向外误差断言，因此无法发现 `pen_out_max 2.01→3.31` 的 P1 回归。

---

## 8. 实际跑过的命令清单（不含 Read / Grep 工具读取）

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && git status --short && echo "=====DIFF STAT=====" && git diff --stat && echo "=====UNTRACKED in reviews=====" && git status --short reviews/2026-12-01-corner-anchors/ spec/ contracts/ manifest.yaml docs/ AGENTS.md agent/rules/ 2>/dev/null
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====TASKBOARD DIFF=====" && git diff -- "docs/07-计划/插件实现任务板-v0.1.md" && echo "=====requirements.json DIFF=====" && git diff -- "docs/01-需求/requirements.json" && echo "=====PRD DIFF=====" && git diff -- "docs/01-需求/PRD-v0.1.md" && echo "=====server.py DIFF=====" && git diff -- "src/plugin-service/server.py"
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====manifest=====" && cat manifest.yaml 2>/dev/null | head -80 && echo "=====contracts files=====" && ls -la contracts/ 2>/dev/null && echo "=====AGENTS.md=====" && head -60 AGENTS.md 2>/dev/null && echo "=====agent/rules=====" && ls agent/rules/
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && echo "=====PYTHON=====" && ./.venv/Scripts/python.exe -c "import cv2,numpy,sys;print('py',sys.version.split()[0],'cv2',cv2.__version__,'np',numpy.__version__)" && echo "=====PROD PSD FILES=====" && for f in "local_data/psd-sources/9788416154274cecb6efe8d5fdaa70dd.psd" "local_data/psd-sources/0171e421f5b744498283ea8fe9828a7d.psd" "local_data/psd-sources/a9a4d8a6ad49465981e2a98c1a24f0db.psd"; do if [ -f "$f" ]; then echo "EXISTS $f"; else echo "MISSING $f"; fi; done && echo "=====external paths=====" && ls "e:/Nine_Cats_document/11.13 生产文件画路径/11.13 生产文件画路径/未制作/拼版/2XL.psd" 2>/dev/null && echo "2XL-OK" || echo "2XL-MISSING"
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom_probe.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_repro.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && if [ -f "output/_critic_repro.json" ]; then echo "=====REPRO JSON EXISTS=====" && cat output/_critic_repro.json; else echo "=====REPRO JSON NOT FOUND, re-run inline====="; fi
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom2.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom3.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom4.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom5.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom6.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom7.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_geom8.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service" && ./.venv/Scripts/python.exe "E:/Nine_Cats/tailoring-clothes-plugin-v2/output/_critic_mutants.py" 2>&1
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && echo "=====AGENTS rules=====" && grep -n "没有证据不算完成\|任务板必须写\|关键实现方案\|没有证据" AGENTS.md && echo "=====measure per-piece lines=====" && grep -n "左袖-XS\|左袖-2XL\|前片-2XL\|右袖-XS\|右袖-2XL" reviews/2026-12-01-corner-anchors/measure.json && echo "=====taskboard P-09/第五轮=====" && grep -n "第五轮\|P-09 |" "docs/07-计划/插件实现任务板-v0.1.md" | head && echo "=====spec lines=====" && grep -n "不能当作 P-09\|边角不超出\|Q12" spec/生产文件验收标准-2026-12-01.md | head
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2" && git status --short -- reviews/2026-12-01-corner-anchors/ output/ src/ manifest.yaml contracts/ docs/07-计划/插件实现任务板-v0.1.md AGENTS.md
```

环境与素材确认输出：

```text
py 3.12.10 cv2 4.14.0 np 2.5.5
EXISTS local_data/psd-sources/9788416154274cecb6efe8d5fdaa70dd.psd
EXISTS local_data/psd-sources/0171e421f5b744498283ea8fe9828a7d.psd
EXISTS local_data/psd-sources/a9a4d8a6ad49465981e2a98c1a24f0db.psd
2XL-OK
```

过程异常（仅影响临时脚本，不影响结论）：

1. `_critic_repro.py` 后台任务 `TaskOutput` 返回 `No task found with ID: ZtJE3c`；改为检查 `output/_critic_repro.json` 已生成并读取，未重复启动。随后收到 exit code 0 的完成通知，但再次 `TaskOutput(full=true)` 仍返回 `No task found`，因此结论仍以已落盘的 `output/_critic_repro.json` 为准。
2. `_critic_geom2.py` G6 中 `inspect.getsource(tmod.CornerReinforcementTests)` 报 `TypeError: built-in class`；`_critic_geom3.py H4` 改为直接读源文件文本，确认测试块不含 `path_outward_error` / `pen_out` / `_sample_outside`。
3. `_critic_geom5.py J3` 初稿冗余表达式 `cm2((80,50)) if False else cm2` 已改为两行独立 `cv2.circle`，脚本随后成功运行。
4. H1/J1 的 `+0` 最初怀疑全由 `used_chords` 造成；`_critic_geom7.py` instrument 显示该 fixture 实际是 `rej_peakout=4`。最终结论把两类证据分开：`peak_out` 解释 H1/J1，`used_chords` 由 `_critic_mutants.py M3` 浅角对照单独证明。

---

## 9. 维度结论汇总

| 维度 | 是否发现缺陷 | Findings |
|---|---|---|
| 正确性 | 是 | 001(P1)、003(P2)、004(P2)、006(P3)、007(P3) |
| 数据与租户 | 否 | 无；纯内存数组，无租户/持久化/跨用户数据 |
| 并发与一致性 | 是 | 006(P3)；无并发缺陷，仅返回别名/精度不一致 |
| 契约 | 是 | 008(P3)；manifest/contracts/既有 reviews 未改，但任务板证据留痕缺失 |
| 安全 | 否 | 无；无 I/O、权限、网络、反序列化或日志敏感信息 |
| 兼容性 | 是 | 005(P3)；`white>0` vs `>127` 口径分裂；TIF 链路未发现缺陷 |
| 可测试性 | 是 | 001(P1)、002(P2)；3 测试 hermetic，但 no-op/4 个 mutant 仍绿，无向外误差断言 |

独立判定：`XS pen_out_max 2.01→3.31px` + `>3px 坏角 26→0` 构成 **P1 回归**（`CRITIC-CORNER-001`），不能据 `corners_gt_3 26→0` 宣称达标；`spec:7` / Q12 公差未定，且新增测试完全未覆盖向外鼓方向。
