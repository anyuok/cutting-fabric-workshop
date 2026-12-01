# 实施规格 · sharp-tip-dropped（唯一可执行最小方案）

日期：2026-12-01。角色：独立 Critic（接续会话），依据用户人工裁决「优先贴合尖角」。
裁决内容：接受路径精确回到 5 个真实尖角、接受前片锚点 81→约 116 与尖角附近点变密，书面授权更新对应稀疏测试口径；等同 `accepted_risk` 授权，但**仅限本文件第 2 节列出的两处测试口径与第 3 节锚点预算**，不得扩大。

证据等级：`output/critic-sharp-tip-spec-verify-2026-12-01.json` 为攻击者 monkey-patch 全链路复刻，**不是已提交实现**；实施后必须重跑第 5 节命令并把结果回填 `proposer.json`。

## 1. 唯一方案：局部「真尖角保护」，不引入 notch_mask

提议者已在 `reviews/.../proposer-response.md:8,31` 撤销 `return_notch_mask` / `protected_tips` 全链路方案。本 spec 采用纯几何、局部改动，**不新增跨函数参数传播**（不改 `prepare_pattern_alpha`、`mask_paths`、`snap_outlying_anchors`、`psd_import.py`）。

### 1.1 新增私有辅助函数（放在 `curve_fit.py` `_sharp_corners` 之后）

```
_real_tip_apexes(binary) -> list[np.ndarray]
```

判据（全部为攻击者已跑通的数值）：

1. `binary = (mask>127)*255`；取 `RETR_EXTERNAL/CHAIN_APPROX_NONE` 最大轮廓 `raw`。
2. `corners = _sharp_corners(raw)`。
3. 与 `_bridge_small_edge_notches` 完全相同的 37×25 闭运算，取 `added=(closed>0)&(binary==0)` 的连通域。
4. 逐 pocket 过滤：`180 <= area <= 864`、`w <= 42`、`h <= 30`、`fill = area/(w*h) <= 0.95`、pocket 中心 25px 内 `_sharp_corners` 数 `>= 4`、最近角点到 pocket 中心 `<= 25px`。
5. 以最近角点为 apex，沿轮廓两侧各走 120px 弧长，弦长均 `>= 60px`。
6. 返回 apex 集合。

阈值来源（实测，见 `critic-sharp-tip-shape-classify` 与 `critic-sharp-tip-overprotect-2026-12-01.json`）：
- XS 5 个真尖角 pocket：area 184/184/184/184/232，fill 0.626/0.626/0.674/0.674/0.921，w=21。
- 2XL 三个误保护反例：area 174/175/175，w=20 或 11，fill≈0.79。
- 合成墨帽缺口：area 242，fill=1.00，nearCorners=4。

**为什么 `area>=180` + `fill<=0.95` 不会误伤 2XL 三个反例**：三者 area 174/175 全部低于 180，直接排除；2XL 两条 hem 折 `(642,3033)/(2166,3035)` 的 `pockets=[]`，根本不进入候选。墨帽缺口虽 area=242 但 fill=1.00 > 0.95，仍被 `_bridge_small_edge_notches` 填平，`test_ink_cap_opens_edge_notch_without_filling_internal_holes` 保持绿灯。`notch_mask` 交集为 0 的问题由此用纯几何阈值解决，无需来源信息。

### 1.2 改 `_bridge_small_edge_notches`（主因，`curve_fit.py:554-590`）

- 函数开头用 `_real_tip_apexes(mask)` 得到 `tips`；可选新增关键字 `protected_tips=None`，为 `None` 时内部计算（旧调用零改动）。
- 在现有候选 pocket 循环里（**保留** `:571-578` 的 edge-clip 守卫与 `:583-588` 的邻居数判据），新增跳条件：`area >= 180 and pocket 中心到任一 tip <= 25px → continue`（不填该 pocket，保留 V 形）。
- 其余行为不变；`protected_tips=()` 显式传入时退化为原行为，便于回退。

### 1.3 改 `_drop_short_corner_folds`（次因，`curve_fit.py:195-219`）

- 签名追加可选 `protected_tips=()`：`def _drop_short_corner_folds(corners, orientation, protected_tips=())`。
- 在现有 flank/mouth/depth/`cross*orientation` 判据**之前**插入：`p2` 到任一 `protected_tips` 距离 `<= 25px → continue`（不删 `ids[2],ids[3]`）。
- 其余判据一字不改；`protected_tips` 默认空 → 旧行为完全兼容。

### 1.4 改 `contour_path`（唯一调用点接线，`curve_fit.py:407-422`）

- 在已有 `outside` 计算之后：`tips = _real_tip_apexes(mask) if mask is not None else ()`（`mask` 参数已存在，无需改签名）。
- 把 `:422` 调用改为 `_drop_short_corner_folds(sharp, orientation, protected_tips=tips)`（`drop_short_folds` 开关语义不变）。

### 1.5 不改的部分（明确排除范围）

- `prepare_pattern_alpha` 三条提前返回保持 2 值；`psd_import.py:183,191,202` 调用不变。
- `mask_paths`、`snap_outlying_anchors` 签名不变；后者 `:719-756` 的近邻零手柄合并保留（其 `true_corners` 来自桥接后轮廓，桥接保留尖角后自动包含 5 个 apex，实测 `within2=5`）。
- 54MB 拼版的 `_merged_piece_alphas` 切片无需改（不传播 notch_mask，故无 crop/pad 对齐问题）。

### 1.6 实测效果（monkey-patch 复刻，`critic-sharp-tip-spec-verify-2026-12-01.json`）

| 项目 | 基线 | 本方案 |
| --- | --- | --- |
| XS 前片锚点 | 81 | **116** |
| XS alpha→路径 max / gt3 | 21.213 / 217 | **2.0 / 0**，cluster 0 |
| XS 路径→alpha p95 / max / gt3 | 1.003 / 4.943 / 14 | **0.989 / 2.0 / 0** |
| 目标尖点最近锚点距离 | 17–46px | 3.61 / 4.0 / 5.1 / 4.0 / 6.4px |
| 2XL 前片锚点 / 保护 tips | 82 / — | **82 / 0**（无误保护） |
| 51 项测试（改测试前） | 全绿 | 1 失败（仅 `:191`） |

## 2. 测试更新清单（用户裁决授权范围）

所有未列出断言一律保持原样。改测试前 51 项仅 1 项失败；按本节改完后预期 `Ran 51 / OK`。

| 文件:行 | 原断言 | 新口径（新阈值） | 实测依据 / 理由 |
| --- | --- | --- | --- |
| `tests/test_psd_contour_regression.py:191` | `assertEqual(close_pairs, 0)`（<15px 点对=0） | `assertLessEqual(close_pairs, 16)`；同时保留 `:175` `near_tip<=3` 与 `:188` `side_means>=40` 不变 | 本方案实测 `close_pairs=14`、`near_tip=1`、`side_means=46.47/46.53`。用户裁决明确接受尖角附近点变密；16 留出 2 对余量，仍可抓到大幅回归 |
| `tests/test_psd_contour_regression.py:204-208,230-232` | `boundary` 取自 `_bridge_small_edge_notches(binary)` 后的白片；`count_nonzero(deviations>3)==0` | `boundary` 改取自**未桥接**的 `binary = (prepare_pattern_alpha(alpha,rgb)>127)*255`（即 `:200` 已有变量），阈值 `>3px` 与断言保持 0 | 本方案实测：未桥接边界 `gt3=0, max=1.0`；旧桥接边界 `gt3=26, max=21.0`。若不改边界来源，恢复的 5 个尖角必然失败（提议者 `proposer-sharp-tip-insert-prototype-2026-12-01.log` 亦证实） |
| `tests/test_psd_contour_regression.py:347-372`（`test_front_left_edge_has_no_short_hook_into_long_vertical`） | 短钩窗口 `8<=x<=15, |y-1293|<=3` 必须为空；左边 >=2 锚点、横向展幅<=0.5 | **不放宽**，全部保持 | 本方案下 2XL 前片 82 锚点与基线一致、短钩 0 个；51 项运行中该项通过。`area>=180` 是避免原忠实方案在此失败的关键 |
| `tests/test_psd_contour_regression.py:425-450`（`test_bag_straight_edge_does_not_keep_raster_stair_anchors`） | 下边缘 >=3 点、连通、bulge>0.85、无 `0.45<=dy<=0.55` 栅格台阶、端点转角<0.5 | **不放宽**，全部保持 | 原 `area>=150` 忠实方案曾把袋布锚点 192→91 导致失败；本方案阈值排除这些 pocket，该项通过 |
| `tests/test_pattern_notches.py:6-25`（`test_ink_cap_opens_edge_notch_without_filling_internal_holes`） | `count==1`、缺口像素为 0、`pointPolygonTest(skim,(600,37))>=0` | **不放宽**，全部保持 | `fill<=0.95` 排除 fill=1.00 的墨帽 pocket，墨帽仍被桥接；该项通过。若该项失败说明判据实现有误，不得改测试掩盖 |

## 3. 双向验收阈值（实施后硬闸门）

1. 反向（主口径，`proposer-sharp-tip-baseline-2026-12-01.py`）：前片 alpha边界→路径 `max <= 3px` 且 `gt3 = 0`；5 个 cluster（`(281,3019)/(1564,626)/(1116,626)/(416,895)/(2264,895)`）全部消失。实测 2.0 / 0 / 0 个。
2. 正向：`路径→alpha` `p95 <= 1px`（实测 0.989），`max <= 3px` 且 `gt3 = 0`（实测 2.0 / 0）；不得退化到基线 4.943 / 14。
3. 锚点：前片上限由 **100 放宽到 `<= 130`**（实测 116，留 14 余量）；贴布仍 4 锚点且位置不变；2XL 前片须 `<= 100`（实测 82）。
4. 51 项单测：`Ran 51 / OK`，按第 2 节改完两处后退出码 0。
5. 54MB 拼版 `a9a4d8a6ad49465981e2a98c1a24f0db.psd` 逐片反向 `max<=3px`；本次未跑，实施后必跑（见第 5 节）。
6. 确认 `notch_mask` / `return_notch_mask` 在 `src/plugin-service` 中 0 命中；`protected_tips` 仅作为 `_bridge_small_edge_notches` 与 `_drop_short_corner_folds` 两处**可选形参**出现，不传播到 `prepare_pattern_alpha` / `mask_paths` / `snap_outlying_anchors` / `psd_import.py`。

## 4. 已知被放宽项与理由（逐条）

| 放宽项 | 从 → 到 | 授权与理由 |
| --- | --- | --- |
| V 侧 <15px 点对（`:191`） | `=0` → `<=16` | 用户 2026-12-01 书面裁决「接受尖角附近点变密，授权更新稀疏测试口径」。实测 14；`near_tip` 与 `side_means` 不放宽，防止尖完全丢失 |
| `:230-232` 边界来源 | 桥接后 alpha → 未桥接 `prepare_pattern_alpha` 输出 | 同一裁决：验收对象改为用户可见的白片边界；3px 阈值本身不放宽，实测 max=1.0 |
| 前片锚点预算 | `<=100` → `<=130` | 同一裁决明确接受 81→约116；130 为验证余量，非重新定义视觉目标 |
| — | — | 短钩、袋直边、墨帽缺口三项**不放宽**，属必须继续通过的守卫；若失败必须修判据而非改断言 |

## 5. 可执行验证命令序列

统一前缀：`cd src/plugin-service && ./.venv/Scripts/python.exe`

```bash
cd src/plugin-service

# 0) 实施前基线（应 Ran 51 / OK，前片 81 锚点、a2p max 21.213/gt3 217）
./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches tests.test_psd_contour_regression
./.venv/Scripts/python.exe ../../output/proposer-sharp-tip-baseline-2026-12-01.py

# 1) 判据实现后：先跑模拟复刻脚本，对照期望数字（area>=180+fill<=0.95）
./.venv/Scripts/python.exe ../../output/critic-sharp-tip-spec-verify-2026-12-01.py
# 期望：XS 前片 116、a2p max=2/gt3=0、clusters=[]、p2a p95=0.989；
#       2XL 前片 82、front_tips=[]；测试仅 :191 一项失败（改测试前）

# 2) 按第 2 节改完两处测试断言后，全量单测必须全绿
./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches tests.test_psd_contour_regression

# 3) 改完后重跑双向距离，核对第 3 节阈值
./.venv/Scripts/python.exe ../../output/proposer-sharp-tip-baseline-2026-12-01.py

# 4) 54MB 合并拼版逐片（baseline 脚本 SRC 常量当前硬编码，先给它加 env 覆盖：
#    把 SRC=ROOT/'src/plugin-service/local_data/psd-sources/978...psd' 改为
#    SRC=Path(os.environ.get('PSD_AUTO_SOURCE', <原默认值>))，并在脚本头 import os）
PSD_AUTO_SOURCE='E:/Nine_Cats/tailoring-clothes-plugin-v2/src/plugin-service/local_data/psd-sources/a9a4d8a6ad49465981e2a98c1a24f0db.psd' \
  ./.venv/Scripts/python.exe ../../output/proposer-sharp-tip-baseline-2026-12-01.py
# 期望：逐片 alpha→路径 max<=3px、gt3=0；若单片失败，按片记录坐标再评估，不得整体回退到旧方案

# 5) 门禁（如走对抗评审流程，--out 指向 output/ 避免在评审目录生成 report.md）
cd ../.. && node scripts/adversarial-review.mjs \
  --critic reviews/2026-12-01-sharp-tip-dropped/critic.json \
  --out output/critic-sharp-tip-gate-check-2026-12-01.md
```

## 6. 回退方案

1. 代码回退粒度仅在 `curve_fit.py`：删除 `_real_tip_apexes`；`_bridge_small_edge_notches` 去掉 `protected_tips` 与 pocket 跳过分支；`_drop_short_corner_folds` 恢复两参签名与无跳过分支；`contour_path:422` 恢复原调用。`prepare_pattern_alpha`/`mask_paths`/`snap_outlying_anchors`/`psd_import.py` 从未改动，无需回退。
2. 测试回退：把 `:191` 恢复 `assertEqual(close_pairs,0)`；`:204-208` 恢复 `boundary` 取自 `_bridge_small_edge_notches(binary)`。
3. 回退后已知状态：51 项全绿、前片 81 锚点、a2p max 21.213/gt3 217，但用户截图中的 5 个尖角问题回归。**回退需重新取得用户书面同意**（原裁决以贴合尖角为目标），不得由实施者单方面执行。
4. 若只需临时关闭：在 `_bridge_small_edge_notches` 与 `contour_path` 中把 `tips` 固定为空（等价于旧行为），比删除代码更安全，便于灰度对照。
