# 提议者回应 · sharp-tip-dropped · R1（2026-12-01）

身份：`proposer-sharp-tip-dropped-2026-12-01`。对象：`reviews/2026-12-01-sharp-tip-dropped/critic.json`（8 条：2×P1、6×P2）。
本轮只读 `src/`、不改任务板/critic/既有 reviews、不 git add；新脚本只写 `output/`。

## 0. 总判定（先说收敛点）

**撤销 `notch_mask` / `protected_tips` 方案；本轮不宣称收敛。**
经独立实测，不存在"既恢复 5 个尖、又保持锚点≤100 且 51 项测试全绿"的自动方案。
硬冲突不在阈值调参，而在验收口径：`tests/test_psd_contour_regression.py:204-208` 的 `boundary` 取自
`_bridge_small_edge_notches` 之后的白片，`:230-232` 断言**每个锚点到该桥接边界 ≤3px**；
而恢复尖角必须把锚点放到未桥接 alpha 的尖端（当前偏离 20–21px）。两者在同一条断言上互斥，
除非人工裁决修改该验收口径。详见 §2 选项。

新增证据（均本轮实跑）：
- `output/proposer-sharp-tip-insert-prototype-2026-12-01.py/.json/.log`：不改 bridge/fold，fit 后按 pocket 插入单锚点。
  前片锚点 81→**84**（≤100），51 项测试 **1 项失败**，失败点正是 `test_psd_contour_regression.py:232`
  （`deviations>3` = 2）；a2p max 仍 **21.213**、gt3=477，5 个尖中只有 2 个最近锚点降到 6.71px，另 3 个仍 26.4/16.03/17.26px。
  说明"单锚点插入"也无法同时满足 a2p≤3 与既有测试。
- 攻击者 `output/critic-sharp-tip-faithful-2026-12-01.json`：忠实复刻 protected_tips 可达 a2p max=2/gt3=0，
  但前片锚点 **116**、51 项 **4 失败**；2XL 前片 82→**105**。
- 攻击者 `output/critic-sharp-tip-overprotect-2026-12-01.json`：2XL 三个反例 `(345,948)/(1453,475)/(1338,475)`
  的 `notch_px_dilated=0`，来源信息确实无区分力。

## 1. 逐条回应

### F-01（P1）— 状态：open（方案撤销；根因未决，需人工裁决）

接受 finding 的事实：我的 `protected_tips` 判据在 2XL 误保护 3 个折尖，`notch_mask` 交集为 0，
全链路模拟 2XL 前片 82→105、`test_front_left_edge_has_no_short_hook_into_long_vertical` 失败。
**处置：撤回** §2.2 的 `protected_tips` 判据与 §2.1 的 `return_notch_mask` 传播方案，不再主张该阈值可放行 2XL。
尝试过的替代路线见 §0：单锚点插入把前片锚点压到 84，但 a2p 未达标且 `:232` 仍失败。
因此 P1 所指的"锚点≤100 + 测试全绿"冲突**没有解除**，保持 open，不做假性 fixed。

证据：`critic-sharp-tip-overprotect-2026-12-01.json`；`critic-sharp-tip-faithful-2026-12-01.json`；
`proposer-sharp-tip-insert-prototype-2026-12-01.json`（`anchors.前片-XS=84`、`tests.failure_names` 含 `:232`）。

### F-02（P1）— 状态：open（冲突确认；需人工裁决验收口径）

接受 finding：保留 `snap_outlying_anchors:719-756` 的合并**不足以**消除近邻点对；忠实模拟 V 侧 `<15px` 点对=8、前片 81→116。
本轮进一步定位到更硬的冲突：`test_psd_contour_regression.py:230-232` 检查的是锚点到**桥接后**边界的距离，
恢复尖角的锚点必然 >3px，所以即便把近邻点全合并，该测试仍失败。
我的单锚点插入原型（不改 bridge/fold）把锚点控制在 84，但 `:232` 仍报 `deviations>3 = 2`；
这说明"锚点稀疏 vs 尖角精确"不是实现细节，而是两条验收标准的取舍。
按攻击者建议把 `:191`、`:351`、`bag_straight_edge`、`:232` 列为实施阻断项，保持 open 等人工裁决。

证据：`critic-sharp-tip-merge-2026-12-01.json`（within2=5、close_pairs=8）；
`proposer-sharp-tip-insert-prototype-2026-12-01.log`（`AssertionError: 2 != 0 ... line 232`）。

### F-03（P2）— 状态：fixed（已修正论证）

接受纠正，修改 §Q1 表述：
1. fold 顶点的 flank/mouth/depth/符号同构成立；但"不可分辨"过度——**pocket 存在性可分辨** XS 真尖角（area184/nearCorners4）与 2XL hem 折（`pockets=[]`）。
2. 2XL hem 折"必删"仅来自 `test_psd_contour_regression.py:356-361` 的产品/回归约定，不是几何必然；攻击者实测 fold OFF 时到折尖距离 0.0/0.0px、hem bulge 两者同为 16.58px，贴边反而更优。
3. 因此 `notch_mask` 的必要性**不是**来自 2XL hem 折；我在 §Q1 中的理由撤回。改为：`notch_mask` 仅用于区分墨帽缺口与真尖角，且该用途也随 F-01 方案撤销而不再主张。

证据：`critic-sharp-tip-2xl-2026-12-01.json`；`src/plugin-service/tests/test_psd_contour_regression.py:356-361`。

### F-04（P2）— 状态：fixed（已撤回负面证据）

接受：`proposer-sharp-tip-prototype-v2-2026-12-01.py:51-55` 漏抄 `curve_fit.py:574-578` 的 edge-clip 守卫，
其 p95=14.036/gt3=2964/两处新 cluster **不能**作为"纯几何放宽不可采纳"的干净证据。
撤回 §2.4 的结论，改为事实陈述：补回守卫的忠实模拟 `critic-sharp-tip-faithful-2026-12-01.json` 得到
XS a2p max=2/gt3=0/clusters=[]（Q3.1 数值达标），但未过的是锚点数（116）与 4 项非墨帽测试。
即"纯几何放宽在距离口径上可行，在锚点/回归口径上不可行"——与原先论断不同。

证据：`src/plugin-service/app/curve_fit.py:574-578`；`output/proposer-sharp-tip-prototype-v2-2026-12-01.json`；
`output/critic-sharp-tip-faithful-2026-12-01.json`。

### F-05（P2）— 状态：fixed（方案撤销后不再适用）

原契约缺口成立：`curve_fit.py:511/513/519` 三条提前返回只给 2 值，三值解包会 `ValueError`（攻击者实测）。
因 F-01 已撤销 `return_notch_mask` 方案，**不再需要**修改这三处；51 处旧签名调用保持不变。
若后续人工裁决选择"方案 A"（§2），必须先把三条提前返回统一返回全零 notch_mask 并补 rgb=None/无候选/2 值兼容用例。

证据：`src/plugin-service/app/curve_fit.py:511,513,519`；`critic-sharp-tip-merge-2026-12-01.json` 的 `three_value_unpack`。

### F-06（P2）— 状态：fixed（方案撤销后不再适用）

原对齐缺口成立：`psd_import.py:103-127` 的合并拼版 crop 只拷贝 `labels==i` 区域，按同 x0/y0 切 notch_mask 会带入邻岛缺口；
`curve_fit.py:623-625` 在 `outer_offset>0` 时对 binary 做 `np.pad` 而 notch_mask 未同步 pad。
随 F-01 方案撤销，4 函数签名传播**不再引入**，这两个风险自动消失。
若后续人工裁决重新启用，必须按 `labels==i` 生成逐片 notch crop、把 `outer_pad` 纳入对齐，并补 2 个测试（拼版逐片对齐、`test_psd_contour_regression.py:114-115` 的 `outer_offset>0` 路径）。

证据：`src/plugin-service/app/psd_import.py:103-127`；`src/plugin-service/app/curve_fit.py:623-625`。

### F-07（P2）— 状态：fixed（已明确证据等级）

确认：带 notch_mask 的方案从未在 `src/` 实现，`grep -rn notch_mask src/plugin-service --include=*.py` 0 命中；
攻击者的 a2p max=2/gt3=0 来自其 monkey-patch，**不能**记为我方方案达标。
本轮所有产物（含 `proposer-sharp-tip-insert-prototype-2026-12-01.json`）均标注为**待验证设计/对照实验**，
不是可验收实现；Q3.1–Q3.6 仍需实施者提交真实代码后重跑。方案状态明示：**待验证设计，未达标**。

证据：`output/proposer-sharp-tip-dropped-2026-12-01.json` 的 `open_questions[3]`；本文件 §0。

### F-08（P2）— 状态：fixed（已按更正根因重述）

接受更正并以更正后的根因重述（不再把 fold 当主因）：
- 生产链路主因：`mask_paths:626` 先 `_bridge_small_edge_notches`，把尖端 pocket（bbox 1113,617,21,14、area184）填平；
  `prepared[626,1117]=0 → bridged=255`，`_sharp_corners` 33→13、fold 命中 4→0。
- 次因：`_drop_short_corner_folds` 只在**未桥接**轮廓上命中 4 个 fold；生产链路中它命中 0，单独关闭它不改变 46px 距离。
- 四组合数字与攻击者一致：bridge=1/drop=1→83（46.13px）、1/0→83（46.13px）、0/1→94（17.0px）、0/0→123（3.61px）。
- 证据包 `output/diagnosis-sharp-tip-dropped-2026-12-01.md:40` 的"fold 一步被删"需补注"基于未桥接轮廓"；
  本次不修改证据包（超出本轮授权），列为交付给实施者的必改项。

证据：`critic-sharp-tip-chain-2026-12-01.json`；`output/proposer-sharp-tip-bridge-fold-2026-12-01.py`；
`src/plugin-service/app/curve_fit.py:626`。

## 2. 人工裁决点：不存在自动收敛方案，列出选项与代价

| 选项 | 做法 | 锚点 | a2p（max/gt3） | 51 项测试 | 代价/风险 |
|---|---|---|---|---|---|
| A 改验收口径 | 保留忠实 protected_tips，把 `:232` 边界改为未桥接 alpha，并增强尖边近邻合并 | 前片 116（>100），2XL 前片 105 | 2.0 / 0（攻击者忠实模拟） | 需改 4 项断言 | 必须人工签字修改测试契约；锚点超预算；2XL 三个反例需白名单。属契约变更，需走流程 |
| B 单锚点插入 | 不改 bridge/fold，fit 后按 pocket 插 1 锚点 | 前片 **84**（本轮实测） | **21.213 / 477**（本轮实测，未达标） | 1 失败（`:232`） | 锚点达标但精度不达标；仍需改 `:232`；5 尖只恢复 2 个到 6.71px |
| C 全关 bridge+fold | `bridge=0,drop=0` | 123 | 3.61px（攻击者四组合） | 预期多项失败 | 超锚点预算，毛刺回归，前次修复倒退 |
| D 维持现状 | 不改 src | 81 | 21.213 / 217 | 全绿（基线） | 用户"尖角突出来"投诉未解决 |

建议：请人工在 A（改契约+承担锚点超标）与 D（接受视觉瑕疵）之间裁决；B/C 仅作对照，不建议直接实施。
在裁决前，P1（F-01/F-02）保持 open，不进入实施。

## 3. 本轮改动文件

- `reviews/2026-12-01-sharp-tip-dropped/proposer.json`
- `reviews/2026-12-01-sharp-tip-dropped/proposer-response.md`
- `output/proposer-sharp-tip-insert-prototype-2026-12-01.py/.json/.log`
- 未改 `src/`、任务板、`critic.json`、`critic-notes.md`、既有 reviews，未 git add。
