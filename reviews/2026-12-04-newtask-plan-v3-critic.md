# 第三轮上下文隔离 Critic 报告：newtask 方案 v3.1 + A0 结果（2026-12-04）

- 评审对象：`output/tests/artifacts/documents/newtask-corner-arc-fidelity-plan-v3.1-2026-12-04.md`（含 §5 A0 锚定）、`newtask-a0-report-2026-12-04.md`、`output/tests/artifacts/data/newtask-a0/a0-spec.json`、`output/tests/artifacts/data/newtask-a0/a0-threshold-freeze.json`（评审时版本 spec_sha256=0892e806…、self_sha256=7455187d…）、业务源码 `src/plugin-service/app/curve_fit.py` 与 `src/plugin-service/app/psd_import.py`（HEAD=6cab598，只读）。
- 上下文隔离说明：评审经独立上下文子代理执行，与提案会话无共享记忆，只读，无修改权限。评审范围按 v3.1 §6 授权定义：四个 P0 是否有实际可执行关闭机制、九个 P1 是否落到确定性检查、内部矛盾、A0 冻结可复现性、A1–A5 判定是否掩盖失败。
- 评审时点：2026-12-04，A0 规格修订 #3 全量重跑与重冻结**之前**（本评审发现的 P1-8/9 触发了该次修订与重跑）。
- 记录性质：本报告为事后书面记录。评审会话于 2026-12-04 执行，原始输出未及时落盘；本文件依据会话留存的判定与发现清单复写，发现项内容以该记录为准，并已在后续第四轮评审中对全部发现逐项独立复核确认。

## 判定：不批准（新增 1 项 P0；问题可收敛，无「方案级不可实施」结论）

## P0 清单（1 项）

- **P0-1**：§2.2 span 级结构门控的偏差量按主基准（谷塌缩后 raw 轮廓）定义——结构 span（bridge 弦、fold 弦等）的 raw 采样点恰在该轮廓上，|signed|≈0 恒成立，门控恒真，P0-4（cap 会覆盖未登记 8–15px 小折叠与口袋口部）的关闭机制不可判定。
- 关闭证据：v3.1 §1 对照表 #7、§2.2 参考几何改为「填实/塌缩前 alpha>127 边界折线」（预注册）；第四轮评审进一步将取点时机钉死为 `curve_fit.py:702` 填实前 binary 与 `:472` 谷塌缩前 per-contour 折线，并核实在该参考几何下结构 span 偏差远大于 1.0px、门控非平凡（见第四轮报告 Q1）。

## P1 清单（8 项）

| # | 发现 | 关闭证据 |
|---|---|---|
| P1-2 | CornerRegistry 消费者清单漏 `_drop_short_corner_folds`（`curve_fit.py:243-275`，调用点 `:482`；remove 集 ids[2]/ids[3] 会删除登记角点） | v3.1 §2.3 第 5 项 fold 剔除豁免 |
| P1-3 | 消费者清单漏 `_pull_anchors_to_white_alpha`（`psd_import.py:134`，调用点 `:419`/`:439`）；`snap_outlying_anchors` `:798-803` 相邻句柄清零链会清掉登记句柄；`:815` is_corner 仅查 following 不查 current | v3.1 §2.3 第 4、6 项 |
| P1-4 | §2.4 机制预算与容差未声明预注册状态 | §2.4 预注册声明 + `a0-budget-freeze.json` 独立 hash 锚 |
| P1-5 | 4XL max_run_px 可分数文档「6/7」与冻结数据矛盾（冻结 JSON 七 region 全部 separable=true，实为 7/7） | v3.1 §5、A0 报告 §6 更正 |
| P1-6 | A2「合法深结构全部点逐点不变」未枚举清单，存在事后增删漏洞 | §2.2 结构点清单六类来源（第四轮 P1-β 补④机读判据与⑥谷塌缩来源） |
| P1-7 | A5 回退语义未定义为失败（旧文「落盘不计入通过」保留回退不影响通过的漏洞） | §2.4⑤ + §4 A5「回退事件=0」+ 跨候选迭代累计 |
| P1-8 | A0 测量实现 paper-pattern 门控漏生产面积条件（`psd_import.py:404-407`：area≥min_piece=min(256,int(w·h·0.0008))、min(raster.size)≥24、area<w·h·0.95、`_is_paper_pattern`） | a0-spec.json 修订 #3 + 全量重跑 11 文件 rc=0 并重冻结 |
| P1-9 | A0 站点/窗口度量混用 crop 局部与图层局部坐标（latent：四站点本轮 crop origin=(0,0) 未受影响） | 修订 #3 统一图层局部帧（控制样本回移后再窗口过滤）+ clip 框架声明 + 重跑 |

## 全文结论

方案方向成立、缺陷可收敛；判定不批准的阻断项为 P0-1 与文档级 P1-2/3/5/7。按授权范围，修正后须再次复审；修正落实与复审结果见第四轮报告（`reviews/2026-12-04-newtask-plan-v3.1-critic.md`）与第五轮快速复审（`reviews/2026-12-04-newtask-plan-v3.1-fast-review.md`）。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：`428526a260eb828f65b8453303d46a53621ef260d5947019631c4295265256a0`
