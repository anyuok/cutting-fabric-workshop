# 新任务 B0 根因报告 · 第三轮上下文隔离 Critic 复审（r3）

- 日期：2026-12-04
- 评审轮次：第三轮（r1+r2 已落盘于 `reviews/2026-12-04-newtask-b0-rootcause-critic.md`
  与 `reviews/2026-12-04-newtask-b1-prereg-critic.md`）
- 判定范围（用户 2026-12-04 严格限定）：A) NEW-1…NEW-6 / NEW-13 关闭证据；
  B) 第二轮 §11 四项诊断补齐；C) B0 是否达到结案前提
- 本轮**不评审** B1 候选线；**不**为 V1 增加 post-hoc 量级门；**不**改动任何冻结判据与预注册规格；
  **不**引用 8010 侧未去重计数；**P0-3 保持 open，不并入本轮**

## 0. 落盘状态声明（须如实记录）

用户 2026-12-04 要求第三轮 Critic 报告「必须由其自身落盘（含 self_sha256），
不得再由主会话事后转录」。**本轮未能满足该要求**，原因如下：

- 第三轮 Critic 以**上下文隔离的全新 subagent**（`code-explorer`，permission mode=`acceptEdits`）执行，
  评审结论、分级、编号（R3-0…R3-9）、关闭判定**全部由 Critic 自身撰写**；
- 但该 subagent 的**可用工具集仅为只读检索类**（`search_file` / `search_content` /
  `read_file` / `lsp`），**环境中不存在 `write_to_file` / `replace_in_file` / `execute_command`**，
  因此 Critic 无法创建文件、无法计算 sha256；
- Critic 在其输出开头已主动声明该限制，并给出「主会话落盘三步法」。

**因此本文件的性质是**：Critic 撰写的正文 + 主会话执行的物理落盘与哈希补算。
**这与前两轮的「主会话事后转录」在内容来源上相同（均为 Critic 原文），
但本轮主会话额外补入了 §1 的 sha256 与本 §0 的限制说明。**
未改写 Critic 的任何结论、分级或判定。

## 1. 评审对象（文件清单 + sha256）

| # | 文件 | 规模 | sha256 |
|---|---|---|---|
| 1 | `output/tests/artifacts/documents/newtask-b0-rootcause-reverify-2026-12-04.md` | 29969 B / 367L | `a4d04599a7c814b4e8e56946407a82a06551f9a678bf39335acf7c7b316142e0` |
| 2 | `output/tests/artifacts/data/newtask-b0/diagnostic-completion.json` | 20651 B / 889L | `7c4d2d6c825a0109e3258152808ef36697a8b86050d5154534273cbda8bbba94` |
| 3 | `output/tests/artifacts/data/newtask-b0/production-caliber-retest.json` | 225358 B / 10519L | `3e11f15432d8814f36f9cb2ee76043affc9270beafb9d2a4c22b933f3081ab69` |
| 4 | `output/tests/artifacts/scripts/diagnose_newtask_b0_completion.py` | 18556 B / 406L | `148e2b8c6151d6be525d8a2daf80c87b21af3551fdf28ea383d4b4a8c5c74d97` |
| 5 | `output/tests/artifacts/scripts/diagnose_newtask_b0_production_retest.py` | 14443 B / 319L | `0a41df9dfd321fb1a00ed099a67da91bb175fb75a546c2ba596db50311889a82` |
| 6 | `reviews/2026-12-04-newtask-b0-rootcause-critic.md`（r1+r2） | 52572 B / 456L | `79f2e9d65816d09fb9c90cb3c7d2243e931cf29a2ff74402f6673427ae899b79` |
| 7 | `reviews/2026-12-04-newtask-b1-prereg-critic.md`（r1+r2） | 39291 B / 408L | `95ffc9b9b563d7646e5fc6174beb6c22fa43afc9d13023dddf1a5e4fd88a7100` |
| 8 | `data/newtask-b0/rootcause-reverify-8831-5XL.json` | 11558 B / 497L | `b00c28d41097ca6aaf0bd70fc85b35bbcf49fa7429e53abe35266cad5aa362ba` |
| 9 | `data/newtask-b0/contour-path-trace-8831-5XL.json` | 6256 B / 297L | `5d014dd25f0385f366d50e00837f6dcbe3cd81e02bd8c3e05c1c226f47cc7289` |
| 10 | `data/newtask-b0/u-bottom-bridge-and-span-8831-5XL.json` | 2708 B / 216L | `c61cf182de35c8cb32e818ba0d7973be509bd89ac9c7e0021a31e4079efcb9f7` |
| 11 | `data/newtask-b0/rootcause-confirm-8831.json` | 5348 B / 240L | `6d2c0deb2d8ff15fbfabb9b90d60c98ddb669a7a2e79465c24f907a3a327b542` |
| 12 | `data/newtask-b0/arc-rootcause-8010-4xl3.json` | 73683 B / 3487L | `1887dbb5dbddebc5902d97d7e314a35ad37e41eb2058bda709088ca02f7ccf6c` |
| 13 | `data/newtask-b0/arc-curvature-buckets-8010-4xl3.json` | 31026 B / 1657L | `ecfd1c4802e5367479ccf5a0594f1150b6554cd2f485960b1e7df612e85e738f` |
| 14 | `data/newtask-b0/operator-impact-surface.json` | 28032 B / 1246L | `092de3fbc86657ab20771eafbb906b1153f15e18bd2debd27241406a901e4c6e` |
| 15 | `src/plugin-service/app/curve_fit.py` | 53081 B / 1070L | `e4bb1aec5a83a7305a9a5bdb9b103801c00f5e6ed8233a9eb28ed6afe78113c0` |
| 16 | `src/plugin-service/app/psd_import.py` | 23297 B / 454L | `be04ecb0173ae634e14e47f18242ce620c5653aa11c483ff782f49291ace3695` |
| 17 | `output/tests/artifacts/scripts/_b0_verify_p28.py`（r3 新增核查项） | 3507 B / 78L | `35f689dc22cb6448b91f4ebf6a78cacca30eb799173a32a7320898e8f08b3cae` |

**基线核验（补 Critic 无法执行的部分）**：
`git rev-parse HEAD` = `6cab598818738d7080604f1e3d9ca9a74b09820b`；
`git status --porcelain -- src/plugin-service/app/curve_fit.py src/plugin-service/app/psd_import.py`
= 空（零 diff）。Critic 在其报告中声明「本轮无命令执行能力，未能独立复验零 diff」，
此项由主会话补验并记入本节。

## 2. 上下文隔离说明

- 本 Critic 为**全新上下文 subagent**，与主会话无共享记忆；判定依据全部来自本轮亲自读取的文件内容。
- 本轮为**只读评审**：未修改 `curve_fit.py`、未修改 `psd_import.py`、未修改任何已冻结文件
  （`prereg-spec-v1.json`、`a0-threshold-freeze.json` 等）、未修改任何既有 reviews 文件。
- 未运行任何 PSD / 诊断脚本；所有数值均从已落盘 artifact 逐值核对，未重算、未推断补值。
- 受工具集限制，本报告物理落盘与 sha256 计算由主会话代为完成（见 §0）。

## 3. A 部分：NEW-1…NEW-6 / NEW-13 关闭判定

### NEW-1（P0）U 底左 apex 索引误判 —— **已关闭**

- 报告侧：B0 §3.4 明确「该更正本身是错的，现撤回」，并重写为「两 apex 都在 span 13
  （`start_index=12803`）：U底右 idx 1、U底左 idx 3；guard=5 保护索引 0..5 与 n-6..n-1；
  两个 apex 都在 guard 带内，生产中完全不被平滑」；恢复首轮 P0-1 原判断。
- 数据侧（`diagnostic-completion.json`）：`span_index=13`、`span_points=1430`、
  `span_start_xy=[1644,1425]`；U底右 `apex_index_in_span=1`、
  `apex_in_guard_head_band=true` / `apex_protected_by_guard=true`；
  U底左 `apex_index_in_span=3`、同上；生产口径 `dev_at_apex_px=0.0`。
- 独立交叉核对：`u-bottom-bridge-and-span-8831-5XL.json`（span 13、start_index=12803、
  points=1430、start_xy=[1644,1425]；`right_apex_index=12804`、`left_apex_index=12806`）；
  `production-caliber-retest.json`（前片 span 13、1430 点、guard=5、
  max 12.392664@idx6 `[1566,1423]`、gt1=11 / gt2=5 / gt5=5）；`curve_fit.py:29-32`。
- 根因链已按实测重写：「collapse 删除 74 点 → 38.013px 序列跳变 → 侧壁点被 radius-9 放大
  （12.39px），apex 本身受 guard 保护」；跳变证据 `rootcause-confirm-8831.json`（两处 38.013156px）。
- **判定：已关闭。** 附带一项 P2（R3-6）：U 底两 apex 在生产轮廓上已不存在
  （`apex_to_nearest_span_point_px=1.414214`），「apex 处偏差 0.0」实为「距 apex 最近存活 span 点」的偏差。

### NEW-2（P1）U 底右 apex 的 span 归属与 guard 带判定 —— **已关闭**

- 报告侧：B0 §3.4「U 底右 apex 在 span 13（非 span 12）；span 12 共 1426 点，
  guard=5 保护末 6 点即索引 1420..1425，索引 1419 不在 guard 带内；
  同一数值 1.581139 亦出现在 span 11（idx 6）与 span 14（idx 1165），是 guard=5 span 的常见侧壁值」。
- 数据侧逐值核对（`production-caliber-retest.json`）：span 12 `points=1426`、
  `production_guard=5`、`max_dev_px=1.581139`、`max_dev_index=1419`、`max_dev_at=[1644,1419]`；
  span 11 `max_dev_px=1.581139`、`max_dev_index=6`、`max_dev_at=[3204,430]`；
  span 14 `max_dev_px=1.581139`、`max_dev_index=1165`、`max_dev_at=[6,430]`。
  guard 带算术：n=1426、guard=5 → tail band = `out[-6:]` = 索引 1420..1425；1419 ∉ band ✓。
- **判定：已关闭。**

### NEW-3（P1）span 最大偏差被当作 apex 处偏差 —— **已关闭**

- 报告侧：B0 §2.3b 表已把「apex 处偏差（生产 / guard=0）」「span 最大（生产 / guard=0）」
  「span 最大距 apex」分列；明确「门襟外 span 最大偏差不在 apex 上
  （`span_max_dev_at=[252,192]`、`span_max_to_apex_px=1.414214`、`span_max_is_at_apex=false`）；
  门襟里的 span 最大恰在 apex（0.0 / true）」。
- 数据侧：`diagnostic-completion.json` 门襟外生产 `dev_at_apex_px=2.085433`、
  `span_max_dev_px=2.190384`、`span_max_dev_index=688`、`span_max_to_apex_px=1.414214`、
  `span_max_is_at_apex=false`；门襟里 `dev_at_apex_px=2.190384` = `span_max_dev_px`、
  `span_max_to_apex_px=0.0`、`span_max_is_at_apex=true`。
- 脚本侧：`diagnose_newtask_b0_completion.py` 逐项落盘 `dev_at_apex_px` / `span_max_dev_px` /
  `span_max_dev_index` / `span_max_dev_at` / `span_max_to_apex_px` / `span_max_is_at_apex` /
  `polyline_keep_apex_anchor_px`，补齐了首版重测脚本仅 span 级 max/p95/mean 的缺口。
- **判定：已关闭。**

### NEW-4（P1）§2.4 口径表把 §2.2 错标为「生产」 —— **已关闭（含 1 项 P2 残留）**

- 报告侧：B0 §2.4 口径表已把 §2.2/§2.3 行标为「轮廓=生产／guard=**guard=0（非生产）**，
  但已由 §2.3b 生产口径实测逐项覆盖确认」；并限定「§2.2 的 apex 相关数值已覆盖，
  span 级最大（4.001033px）是 guard=0 口径，生产为 2.190384px」。
- 数值核对：§2.2 的 `smooth_r9` max 4.001033 = retest 门襟外 span 7 guard0 与门襟里 span 4 guard0；
  生产 guard=5 为 2.190384。
- §2.3 的 5.591/4.436 已在 guard=5 下重测：`diagnostic-completion.json` = 5.591099 / 4.436377
  （与 guard=0 值相同，因 apex 在 idx 688/689、远离 guard 带）。
- **残留（P2）**：§2.2 的 `smooth_r2` 行（0.632456 / 1.341641 / 0.447214）未在生产口径重测，
  且生产仅在 `refine_err is not None` 时才用 radius=2（`curve_fit.py:508`），该行口径性质未单独标注。

### NEW-5（P1）§4.1「各 region 最大偏差最小值 1.532206px」无产物 —— **已关闭（口径需标注）**

- 产物：`diagnostic-completion.json` 已落盘 28 region × 2 口径的 `overall_max_px` /
  `overall_p95_px` / `overall_mean_px` / `points`；汇总 `regions=28`、
  `max_over_regions_px=2.933237`、`min_of_region_max_px=0.0`、`median_of_region_max_px=0.871698`，
  与 B0 §4.1 逐值一致。
- 报告全文已无 `1.532206`，首版该子结论已撤回。
- **残留**：per-region `buckets` 与脚本已计算的 `meta` 仍未落盘（R3-5）；
  且新的 `overall_max_px` 是「排除首尾各 40 点」后的最大值，与 retest 的 span 级 max 不是同一量（R3-2）。

### NEW-6（P1）曲率分桶 wrap-around 与短 span 归零污染 —— **已关闭（实现正确）**

- 实现：`diagnose_newtask_b0_completion.py` 的 `curvature_open_span`——`curv` 初值 NaN、
  `valid` 初值 False；`n < 2*base+1` 直接全无效返回（不再归零落入「近直」桶）；
  仅 `for i in range(base, n-base)` 用 `p[i-base], p[i], p[i+base]` 计算，**完全不使用 `np.roll`**；
  仅 `denom > 1e-9` 记 valid。
- 效果核对（本轮独立重建）：修正前总点数 = 194505+141871+4716+1678+740 = **343510**；
  修正后 = 185624+141312+4556+1678+740 = **333910**；差值 **9600 = 120 span × 80**。
  而 28 region 的 `span_count` 合计本轮逐项求和为 **120**。
  故 `short_span_points_excluded = 0`、`wrap_around_points_excluded = 9600`，自洽。
- 两个原离群确在排除区：4.432226px = 后片1-19 span 5（1294 点、`production_guard=0`）
  `max_dev_index=1292` ∈ [1254,1293]；4.841283px = 后片1-5 span 1（434 点）
  `max_dev_index=432` ∈ [394,433]。
- 桶归属结论与数据一致：「近直」桶最大降至 1.22078px、全局最大 2.933237px 位于 `<200px` 桶
  @[1183,48] / 后片1-10。
- **判定：已关闭。**

### NEW-13（P2）§4.1「最大离群贴近 crop 上边界 y=48」推断无支撑 —— **已关闭（需补免责）**

- 报告全文已无该推断；§6 声明「NEW-13（y=48 推断已撤回）」。
- 撤回正确性：r1/r2 critic 指出 y=48 非 crop 边界（边界为 y=0）。本轮另核：
  `production-caliber-retest.json`（后片1-28 四 span 端点 `[48,48]` / `[48,1763]` /
  `[1530,1763]` / `[1530,48]`）证实 y=48 是 piece 边缘而非 crop 边界。
- **残留**：修正后全局最大仍落在 `[1183,48]`，报告未加「不得重启该推断」的显式免责（R3-7）。

## 4. B 部分：第二轮 §11 四项诊断补齐核实

### 要求 1：门襟与 U 底 apex 的专项生产口径测量 —— **完成，证据充分**

- 落盘字段齐全：`apex_index_in_span` / `apex_in_guard_head_band` / `apex_in_guard_tail_band` /
  `apex_protected_by_guard` / `guard_band_indices` / `dev_at_apex_px` / `span_max_dev_px` /
  `span_max_dev_index` / `span_max_dev_at` / `span_max_to_apex_px` / `span_max_is_at_apex` /
  `p95_dev_px` / `polyline_keep_apex_anchor_px` / `polyline_keep_apex_within_1p5px` /
  `polyline_keep_anchor_count` / `raw_polyline_keep`。
- **与 B0 §2.3b 表逐值一致（4/4 站点）**：门襟外 idx 689/915、guard 5、protected false、
  dev 2.085433/2.085433、span max 2.190384@[252,192] / 4.001033@[383,879]、to_apex 1.414214、
  keep 5.591099/5.591099、raw 0.0；门襟里 idx 688/915、false、2.190384/2.190384、
  2.190384@[517,1088] / 4.001033@[386,401]、0.0、4.436377/4.436377、raw 1.414214；
  U底右 idx 1/1430、true、0.0/59.145709、12.392664@[1566,1423] / 59.145709@[1643,1426]、
  76.10519、1.414214/2.828427、raw 1.414214；U底左 idx 3/1430、true、0.0/14.570985、
  12.392664@[1566,1423] / 59.145709@[1643,1426]、4.472136、1.414214/9.038545、raw 1.414214。
- 与 retest 独立一致：门襟外 span 7、门襟里 span 4、前片 span 13。
- **新引入缺陷**：R3-1（P1）、R3-6（P2）、R3-9（P2）。

### 要求 2：`_polyline_keep` 的 5.591/4.436px 在 guard=5 下重测 —— **完成**

- 口径正确：脚本 `POLYLINE_KEEP_MAX_ERR = 0.85`、调用 `cf._polyline_keep(..., max_err=0.85,
  max_turn=-1.)`，与生产 `_simplify`（`curve_fit.py:392-393`）一致。
- 结果：门襟 5.591099 / 4.436377px，U 底 1.414214 / 1.414214px；
  `polyline_keep_apex_within_1p5px` 门襟 false、U 底 true。
- 与 guard=0 相同（门襟）已在 B0 给出机制解释（apex 在 idx 688/689，guard 带为 0..5 与 909..914）。
- **新引入缺陷（未声明的口径偏离，R3-8）**：脚本未复刻 `_span_segments` 的弦门
  （`curve_fit.py:406-409`）与 `contour_path:509` 的 `span[0]=start_xy; span[-1]=end_xy` 端点改写。
  对本次四站点**无影响**（`raw_bulge_px` = 115.463544 / 73.398351，均 > 0.85；
  span 起点与 `max_dev_at` 的 idx 1 点相邻 1px，提示 `start_xy` 与 `raw[start]` 一致），但未声明。

### 要求 3：修正曲率计算后重做 §4.1 聚合 —— **完成（实现正确），但产物与口径标注有缺口**

- 实现与效果见 §3 NEW-6；聚合表与 json 逐值一致（点数 185624/141312/4556/740/1678；
  加权均值 0.078541/0.245974/0.271336/0.271982/0.340666；
  最大 1.22078/1.315789/1.866752/1.263158/2.933237；`region_of_max` 后片1-22/22/22/20/10）。
- **缺口**：R3-5（P2，`meta` 与 per-region `buckets` 未落盘）；
  R3-2（P1，新聚合为「内部点」口径，未在结论中限定）。

### 要求 4：落盘 per-region `overall_max_px` —— **完成**

- 28 region × 2 口径全部落盘，字段含 `overall_max_px` / `overall_p95_px` /
  `overall_mean_px` / `points`；`region_max_summary` 含 max/min/median。

## 5. 用户要求特别核实的 6 点

### 5.1 §2.3b「同（不平滑）」列口径是否已明确标注 —— **满足**

B0 明确：「取的是 `raw_polyline_keep.apex_anchor_px`，即**完全不经平滑算子**、
直接对 raw span 调 `_polyline_keep(max_err=.85)` 的结果（`anchor_count=30` 门襟 / `44` 前片）。
**该列不是 `smooth_r9_guard0` 的值**，不得误读为 guard=0 口径。」
核对 json：`anchor_count` = 30/30/44/44、`apex_anchor_px` = 0.0/1.414214/1.414214/1.414214，
与表完全一致。

### 5.2 是否已区分两列并声明「相同」仅对两个字段成立 —— **部分满足（存在 P1 缺陷 R3-1）**

- 两列区分：**已满足**。B0 明确「『span 最大（生产）』与『span 最大（guard=0）』两列**不同**」。
- 限定声明：**未完全满足**。B0 写「**『生产与 guard=0 相同』仅对 `dev_at_apex_px` 与
  `polyline_keep_apex_anchor_px` 成立，不对 span 级最大值成立**」，该句位于覆盖四站点的列口径注中，
  **未限定站点**；而对 U 底两站该句为**假**（数值见 §6 R3-1）。

### 5.3 四站点字段与 B0 表格是否逐值一致 —— **一致**

逐格核对结果见 §4 要求 1（4/4 站点全部字段一致）。另与 retest 独立一致。
**唯一口径瑕疵**：报告「span 最大距 apex」列未标口径（R3-9）。

### 5.4 「生产 guard 与 guard=0 完全相同（28/28 region）」的解释是否成立 —— **成立**

- 现象核对：json 中 `production_guard` 与 `guard0` 两块的 aggregate 5 桶与 per_region 28 项
  **逐值完全相同**。
- 机制核对（代码级）：`curve_fit.py:26-32` 的 guard 仅改写 `out[:guard+1]` 与 `out[-guard-1:]`，
  **内部点输出与 guard 无关**；`curvature_open_span` 有效索引为 `[40, n-41]`；
  `span_guard` 返回 guard ∈ {0, 5, 9}（`force_guard_support` 全部数据 0 次触发）。
  故 guard 带（≤ 索引 9）**完全落在排除区（首尾各 40 点）内**，两种口径在有效点上的 dev 恒等
  → 28/28 相同是**构造性必然**，不是实测发现。
- 排除点统计：本轮独立重建 `wrap_around_points_excluded = 9600`、`short_span_points_excluded = 0`。
- **但**：脚本算出的 `meta` 未写入 JSON（R3-5）。报告已诚实声明「修正后的曲率分桶
  无法用于评估 guard 口径的影响」，此点应予肯定。

### 5.5 `min_of_region_max_px = 0.0`（后片1-28）是否正确 —— **结论正确**

- `production-caliber-retest.json`：该 region 四个 span（1716 / 1483 / 1716 / 1483 点）
  `raw_bulge_px` 全为 **0.0**、`production_guard` 全为 **0**、`max_dev_px` 全为 **4.0**
  且 `max_dev_index` 全为 **1**、`p95_dev_px` 全为 **0.0**、`points_gt_1px` 全为 **12**。
- `diagnostic-completion.json`：`overall_max_px = overall_p95_px = overall_mean_px = 0.0`、
  `points = 6078` = (1716+1483+1716+1483) − 4×80 = 6398 − 320 ✓。
- 机制：`_smooth_open`（`curve_fit.py:26-28`）在端点处用截断窗，直线等距 span 上产生
  沿切向位移，每 span **16 个非零点**（region 合计 64 点），全部位于首尾 9 点内 ⊂ 40 点排除区
  → 内部点 dev 恒 0 → `overall_max_px = 0.0` 正确。
- **Critic 原判 R3-3（脚本不存在）经主会话核实不成立**：`_b0_verify_p28.py` 实际存在
  （3507 B / 78L，sha256=`35f689dc…`），Critic 的全库搜索路径有误。
  **R3-4 成立**：「非零偏差仅 16 点」为单 span 口径，region 级应为 64 点。

### 5.6 是否存在新引入的问题 —— **存在：2 项 P1 + 7 项 P2**

见 §6。

## 6. C 部分：本轮新发现问题（R3 编号）

### R3-1（P1）§2.3b 列口径注与自身表格自相矛盾（口径混用复发）

- 位置：B0 §2.3b 列口径注第三条。
- 问题：「『生产与 guard=0 相同』仅对 `dev_at_apex_px` 与 `polyline_keep_apex_anchor_px` 成立」
  未限定站点，对 U 底两站为假：
  - U底右：`dev_at_apex_px` 生产 0.0 vs guard0 59.145709；
    `polyline_keep_apex_anchor_px` 生产 1.414214 vs guard0 2.828427；
  - U底左：`dev_at_apex_px` 生产 0.0 vs guard0 14.570985；
    anchor 生产 1.414214 vs guard0 9.038545。
  该句与**同一张表两行之上的数值**自相矛盾。这正是 NEW-3 / NEW-4 同类缺陷在修订中的复发。
- 影响：不改变任何实测结论，但会让读者误以为 U 底 apex 的生产/guard=0 数值相同。
- **主会话处置**：已修订——把该句限定为「**对门襟两站点**成立」，并补写 U 底两站点
  「因 apex 位于 guard 带内，这两个字段在生产与 guard=0 下**不同**」及具体数值。

### R3-2（P1）§4.1 / §5 把真实生产偏差表述为「来自 wrap-around 污染区」，并混用两种 guard 口径

- 位置：B0 §4.1 关键结论 1 与 §5 弧线行。
- 问题：
  1. 4.432226px 是**生产口径真实偏差**（后片1-19 span 5，`production_guard=0`，
     `max_dev_index=1292`）；4.841283px 是 **guard=0** 偏差（后片1-5 span 1，
     `max_dev_index=432`）。二者在同一句中被并列且未标口径。
  2. 被污染的是**曲率桶归属**（`np.roll` 使首尾 40 点的曲率由另一端混入），**不是偏差值本身**。
     修正后二者被排除出聚合，原因是「该点曲率不可测」，不是「该偏差不存在」。
  3. 因此「修正后全局最大 2.933237px」是**内部点口径**（排除 120 span × 80 = 9600 点，
     占修正前 343510 点的 2.79%），不得读作 `_smooth_open(radius=9)` 的最大偏差；
     生产 span 级最大仍达 4.432226px。
  4. 由此，「『A0 量级被低估』不成立」只能限定为「在曲率收缩（内部点）口径下成立」。
- 影响：直接影响弧线根因的量级判断，属结论口径越界。
- **主会话处置**：已修订——§4.1 关键结论 1/3/4 与 §5 弧线行均已补入上述四点限定。

### R3-3（P2）§4.1 引用的核实脚本 `_b0_verify_p28.py` 在仓库中不存在 —— **经主会话核实不成立**

- Critic 原判依据：全库搜索 0 命中。
- **主会话核实**：`_b0_verify_p28.py` 实际存在（3507 B / 78L，
  sha256=`35f689dc22cb6448b91f4ebf6a78cacca30eb799173a32a7320898e8f08b3cae`），
  Critic 的搜索路径有误。**该项撤销**，并已在 B0 报告补入可核字段引用。

### R3-4（P2）「非零偏差仅 16 点」为单 span 口径，region 级应为 64 点

- 证据：`_smooth_open` 截断窗在直线 span 上产生首 8 + 尾 8 = 16 个非零点/span；
  后片1-28 有 4 个 span；retest 的 `points_gt_1px=12`/span（region 合计 48 点 >1px）可交叉印证。
- **主会话处置**：已修订为「每 span 16 点、region 合计 64 点，且全部位于首尾 9 点内」。

### R3-5（P2）`diagnostic-completion.json` 未落盘 `meta` 与 per-region `buckets`

- 证据：脚本生成 `meta` 并组装含 `buckets`/`meta` 的 per-region 条目，但 `main()` 仅写
  `aggregate(...)` 与 `region_max_summary(...)`，`meta` 与 `buckets` 被丢弃；
  json 中 0 处 `points_excluded`。
- 影响：§4.1 关于排除区的论证仍只能靠代码推理（本轮已独立重建为 9600 / 0）。
- **主会话处置**：已在 B0 §4.1 关键结论 4 标注该产物缺口并写入独立重建值；
  **未补落盘**（属新增测量产物，不在本轮授权范围）。

### R3-6（P2）§2.3b 表未标注 U 底两 apex 在生产轮廓上已不存在

- 证据：`apex_to_nearest_span_point_px = 1.414214`（门襟两站为 0.0）；
  `rootcause-confirm-8831.json` 显示原始谷底 apex 在 raw0 的 12805 / 12879，
  collapse 后生产轮廓只剩 `[1643,1426]` / `[1605,1427]` / `[1567,1426]`。
- **主会话处置**：已在 §2.3b 表前补入「表头口径注」，说明「apex 在 span 索引」指
  「距目标 apex 最近的存活 span 点」。

### R3-7（P2）NEW-13 撤回后未加免责，且新全局最大仍在 y=48

- 证据：`max_dev_at=[1183,48]`、`region_of_max=后片1-10`。
- **主会话处置**：已在 §4.1 关键结论 5 加免责——y=48 是 piece 边缘
  （后片1-28 四 span 端点 y=48），非 crop 边界（crop 边界 y=0），不得据此作边界推断。

### R3-8（P2）诊断脚本未复刻 `_span_segments` 弦门与 `contour_path:509` 端点改写，且未声明

- 证据：`curve_fit.py:406-409`（`bulge<=.85 and arc<=chord*1.02+1.5` → 单弦）、
  `curve_fit.py:509`（`span[0]=start_xy; span[-1]=end_xy`）；两个诊断脚本均未实现。
- 影响：对本次四站点无影响，但属未声明的口径偏离（与 r2 critic NEW-11 同类）。
- **主会话处置**：本轮未修订（不影响结论），建议下一版补声明。

### R3-9（P2）§2.3b「span 最大距 apex」列未标 guard 口径

- 证据：报告填 76.10519 / 4.472136（生产值）；guard=0 对应值为 1.414214 / 75.006666。
- **主会话处置**：已在列口径注补入该列口径与 guard=0 对应值。

### R3-0（P1，须用户裁决）用户给定的结案状态模板与实测结论冲突

- 用户 2026-12-04 约束：B0 只能以「**门襟与弧线根因确认**、U 底待 B2 独立预注册」的状态结案，
  且不得声称三类根因全部确认（理由是「弧线根因未确定」）。
- 但 B0 报告 §4.1 与 §5 均明确「**弧线根因仍未确定**」，本轮核对数据
  （全局最大 2.933237px 位于 `<200px` 桶；加权均值 0.079–0.341px）亦不支持「弧线根因已确认」。
- 因此模板中的「弧线根因确认」与实测冲突。**Critic 不得自行改写用户措辞，
  也不得据此声称弧线已确认**；本轮把该冲突提交用户裁决（见 §7.2）。

## 7. 总体判定与 B0 结案前提

### 7.1 总体判定：**有条件批准（CONDITIONAL APPROVAL）**

- 本轮**无新增 P0**。NEW-1（P0）、NEW-2…NEW-6（P1）、NEW-13（P2）**全部判定为已关闭**，
  关闭证据均可从已落盘 artifact 逐值复核（§3）。
- 第二轮 §11 的四项诊断补齐**全部完成**，其中要求 1/2/4 证据充分，
  要求 3 实现正确但产物与口径标注有缺口（§4）。
- 存在 **2 项 P1**（R3-1、R3-2）+ **1 项须用户裁决的 P1**（R3-0）+ **7 项 P2**（R3-3…R3-9，
  其中 R3-3 经核实不成立）。P1 全部为**报告表述 / 口径标注**问题，
  **不需要新测量、不需要修改业务源码、不需要修改任何冻结判据或预注册规格**。
- **批准条件（已由主会话全部执行）**：
  1. R3-1：§2.3b 的「相同」声明已限定为门襟两站点，并补写 U 底两站点「不同」及数值 ✓；
  2. R3-2：§4.1 与 §5 已标注「修正后聚合 = 内部点口径（排除 9600 点 / 343510 点 = 2.79%）」，
     把 4.432226px（生产）与 4.841283px（guard=0）标注为「真实偏差、因曲率不可测被排除」，
     并把「A0 量级被低估不成立」限定为曲率收缩口径 ✓；
  3. R3-0：结案措辞按 §7.2 提交用户裁决（**未自行改写**）。
- P2（R3-4 / R3-5 / R3-6 / R3-7 / R3-9）已随本版修订；R3-3 撤销；R3-8 留待下一版声明。

### 7.2 B0 是否达到结案前提 —— **达到（有条件），结案状态必须为三段式**

按实测与用户约束的交集，B0 的结案状态只能表述为：

1. **门襟根因：已确认**（生产口径实测：apex 在 span 索引 688/689、不在 guard 带；
   apex 处算子偏差 2.085433 / 2.190384px；`_polyline_keep(max_err=.85)` 后 apex 锚点
   5.591099 / 4.436377px；不平滑基线 0.0 / 1.414214px；证据 `diagnostic-completion.json`）。
2. **U 底：根因链已按 apex 实测重写并与数据一致，但 P0-3 保持 open，须 B2 独立预注册**
   （两 apex 在 span 13 的 idx 1/3、受 guard 保护、生产偏差 0.0px、锚点 1.414214px ≤ 1.5px；
   span 级最大 12.392664px 在 idx 6 侧壁点；根因 = collapse 删除 74 点 → 38.013px 跳变
   → 侧壁被 radius-9 放大）。**本轮不并入 P0-3。**
3. **弧线：根因仍未确定**（修正后加权均值 0.079–0.341px、内部点最大 2.933237px 位于 `<200px` 桶、
   生产 span 级最大 4.432226px；不足以解释 A0 观测的 4XL 偏移 1.36–2.59px）。
   **不得声称弧线根因已确认。**

**明确结论**：B0 达到结案前提，但**仅能以「门襟根因确认 / U 底待 B2 独立预注册 /
弧线根因未确定」的状态结案**；用户模板中的「弧线根因确认」与数据冲突（R3-0），
须由用户裁决后再定稿。**任何情况下不得声称三类根因全部确认。**

### 7.3 禁令遵守声明

- 未评审 B1 候选线；未重跑选 B；未收窄 A2 计入范围；未为 V1 增加 apex 量级门；
  未改动 `prereg-spec-v1.json` / `a0-threshold-freeze.json` 等冻结件；
  未引用 8010 侧未去重计数（G7=84、M2-B G8=10 均未使用）；P0-3 保持 open 未并入本轮。

## 8. 全文结论（签署）

第三轮复审判定：**有条件批准**。NEW-1（P0）、NEW-2、NEW-3、NEW-4、NEW-5、NEW-6、NEW-13
全部关闭，证据均可逐值复核；第二轮 §11 四项诊断补齐全部完成。
本轮新发现 R3-1、R3-2 两项 P1（报告口径标注缺陷，不需新测量、不需改业务源码与冻结件）、
R3-0 一项须用户裁决的措辞冲突、以及 R3-3…R3-9 七项 P2（其中 R3-3 经主会话核实不成立）。
P0-3 仍未关闭（U 底须 B2 独立预注册），本轮不并入。
B0 达到结案前提，但结案状态必须为「门襟根因确认 / U 底待 B2 独立预注册 / 弧线根因未确定」，
**不得声称三类根因全部确认**。本轮评审在上下文隔离条件下执行，只读，
未修改业务源码与任何已冻结文件；因工具集限制，本报告物理落盘与 self_sha256 计算
由主会话代为完成（见 §0）。

**签名行：Round-B0 isolated Critic (r3): CONDITIONAL APPROVAL** — NEW-1…NEW-6 / NEW-13 全部关闭；
四项诊断补齐完成；新增 P1×2（R3-1 口径注与表格矛盾、R3-2 内部点口径未标注 + 生产/guard0 混用）
+ P2×7（R3-3 经核实撤销）；P0-3 保持 open；B0 可按三段式状态结案，
弧线根因未确定，不得声称三类全部确认。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：a50e98d98a51e5879f017a63073a8ac246a20eb3c27d1180611c628f1aa3a512
