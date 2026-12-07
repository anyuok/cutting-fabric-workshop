# 独立 Critic 终审报告 — 可见轮廓描边笔实现 diff（r1+r2）

- reviewId: `2026-12-06-visible-outline-impl-critic`
- 日期: 2026-12-06
- 结构化 findings: 本目录 `critic.json`（符合 `contracts/review-findings.schema.json`）

## §0 落盘与隔离声明

- **上下文隔离**：r1 全部 findings 由 `code-explorer` 独立子代理在隔离上下文产出
  （18 次只读工具调用），与提议者（实现会话）无共享上下文。
- **已知限制**：`code-explorer` 工具集只读，无写盘/执行能力。
  故本报告为「Critic 撰写正文 + 主会话物理落盘与哈希补算」，不声称 Critic 自行落盘。
- 主会话在 r2 对 C-04/C-05/C-06/C-11 完成修复并补齐关闭证据；
  修复内容与重验证据逐条登记于 `critic.json`，未推翻或改写 r1 任何 finding 原文。

## §1 评审对象（sha256 前 16 位）

| 对象 | sha256 |
|---|---|
| 工作区 curve_fit.py（r1 评审时点） | `bf146c9a5a9fc48e` |
| 工作区 curve_fit.py（r2 修复后） | `c2b30c997237f2f6` |
| 工作区 psd_import.py | `8c31e91d371adcaf` |
| 工作区 test_psd_contour_regression.py | `cf3942c231e02eda` |
| HEAD 基线 curve_fit.py 副本 | `e8fbc944a75422ab` |
| HEAD 基线 psd_import.py 副本 | `e0321deae211efe4` |
| HEAD 基线 test 副本 | `76a2e588e980abcf` |
| verify_visible_outline.py | `8efd3b9d684c60eb` |

## §2 Findings 清单（P0/P1/P2）

| id | sev | 状态 | 一句话 |
|---|---|---|---|
| C-01 | P3 | advisory | 洪泛被 ~raw_b 严格掩码，不吞实体 |
| C-02 | P2 | open | 孔洞环尖刺反射角圆角缺口可超 2px 预算（当前生产文件无孔洞环，未触发） |
| C-03 | P3 | advisory | 凸角圆弧矢高 0.4px 成立；退化法线长路 sweep 为理论风险 |
| **C-04** | **P1** | **fixed** | band 对齐主循环 chord_hugs_band 分支原为死分支（潜缝锚点从未删除）→ 已改为贴带弦重投影重填 |
| **C-05** | **P2** | **fixed** | _detour_fix 组件构建误用全部 band 像素（恒 no-op + fringe 误删通道）→ 已改 fmk 掩码 + 连接弦贴带守卫 |
| **C-06** | **P2** | **fixed** | 角点自检 _corner_normal 帧错位（裁剪帧 vs padded 帧）→ 已 +pad |
| C-07 | P3 | advisory | psd_import 接线对 inner==0/多岛严格等价 HEAD（4XL 28/28 逐点 0.0px 复验） |
| **C-08** | **P1** | **open** | anchors 守卫 700 正常报警：实测 1066>700；不得再放宽，交用户裁决 |
| C-09 | P3 | advisory | verify 脚本无判据逻辑，只增明细成立；无改动前副本可 diff |
| C-10 | P3 | advisory | band pass 无越界/错位；整环 far 与宽缺口均有保护 |
| C-11 | P3 | fixed | L1389 死变量已删；无调试残留；pen_raster_dt 唯一定义；_outline_context 静默 except 未改（advisory） |

## §3 关闭证据（r2）

- C-04：修复后 `test_visible_outline` 20 OK；verify XS/5XL 重跑失败集不劣于修复前；
  后片-XS p2v 3.61→1.00 达标、5XL 右袖 p2v 8.25→2.24。
- C-05：修复使链插入真正生效（右袖-5XL 一度 v2p 达标）；出现左袖-5XL p2v 11px 回归后
  加「连接弦贴带守卫」（anchor→链端、链端→anchor 两条直弦逐采样 dt≤2.0 才插入），
  回归消除（左袖 p2v 1.41）。右袖-5XL 指切在该守卫下回退为失败（连接弦不贴带被正确拒绝）
  ——如实记录：右袖类仍属已知拟合桥接语义失败，交用户裁决。
- C-06：修复后 verify 重跑角点指标无回归（5XL no-anchor 10、XS 7；dev_max 不变）。
- C-11：L1389 删除；全文无 print/pdb；pen_raster_dt 唯一定义。
- 全量重跑：test_visible_outline 20 OK；test_auto_psd 10 OK；
  test_psd_source_export 24 OK；test_pattern_notches 1 失败（HEAD 预存，F-02 边界）；
  test_psd_contour_regression 19/20（唯一失败=anchors 1066>700，C-08 open）；
  4XL (7) 零偏移复验 28/28 max=0.0px。

## §4 全文结论

r1：P0=0，P1=2（C-04、C-08），P2=2（C-05、C-06）。r2：C-04/C-05/C-06/C-11 关闭（fixed，证据见 §3）；
**未关闭 P0=0、P1=1**——C-08 性质为测试守卫正常报警（anchors 1066 > 700），
按裁决不得再次上调守卫；处置选项（收缩锚点生成密度 vs 裁决上调上限 vs 接受行 8 未通过）交用户裁决。
袖/帽指切类 §5.3 未达标行的根因定位（拟合阶段桥接语义，F-02 冻结）未被本轮发现推翻
——Critic 明确：手指包络修复走主循环 far_comps 路径，与失效的 _detour_fix 无关；
r2 修复后该机制部分生效（右袖 p2v 改善），但指切 v2p 大偏差仍需撤销拟合桥接语义的用户裁决。

## 签名行

- Critic（r1）: code-explorer 独立子代理（上下文隔离）
- 落盘与 r2 复核: 主会话（CodeBuddy 指挥会话），2026-12-06
- self_sha256: 计算「本行之前全部文件字节（去除末尾一个 CRLF）」：

self_sha256: e7fd65cc81d30c7308f03101739f2f455c9f087e763448fe22bcfe87294cec82
