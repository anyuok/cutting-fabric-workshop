# 独立 Judge 裁决：8831/8010 真实反馈第二轮修复

- 裁决：**PASS**
- 未关闭 P0/P1：**0**
- 非阻断项：F-02 `P2 open`
- Photoshop 用户验证：**待完成**
- P-09：继续保持**待验证**

## F-01 · P1 fixed

接受 Critic 的关闭结论。

`src/plugin-service/app/psd_import.py:351-369` 已在采用 merged-nest 的 1px erosion candidate 前比较外轮廓数与孔洞数；candidate 为空或拓扑计数变化时保留原 `target`。`read_regions` 的 merged-nest 分支在 `:436-444` 通过 `_fit_pattern_paths(..., inset_edge=True)` 进入该守卫，没有绕过路径。

对应测试明确覆盖原 Critic 的两条复现：

- 1–2px 窄材料桥内收后仍为一个 path；
- 近边孔洞内收后仍保留 hole loop。

Judge 独立复跑：

- `test_real_feedback_geometry.py`：`Ran 4 tests in 0.080s`，`OK`；
- `test_bridged_target_consistency.py`：`Ran 2 tests in 0.062s`，`OK`。

因此 F-01 的原 P1 复现已被实现守卫和专项测试共同关闭。

## F-02 · P2 open

F-02 可作为非阻断测试债接受，但不能写成已关闭。

当前代码与真实 8831 探针支持方向判断本身正确：凸尖继续进入 protected tips，凹 U 缺口被放行并桥接。然而 Critic 的 no-tip mutant 证据表明，把 `_real_tip_apexes` 替换为恒返空列表后 45 项测试仍通过；现有测试只锁定“凹角不能被保护”，没有锁定“合法凸尖必须继续保护”。

这是明确的未来回归风险，但没有证据表明当前实现错误，严重级为 P2，按评审门禁不阻断本轮 PASS。后续应增加能杀死恒空 mutant 的凸尖正向测试。

## 真实对比证据边界

- 8831：路径数保持 10/10；整体中位 Chamfer `3.133→2.901px`，右帽 `3.100→2.898px`。但最大 Chamfer `7.291→8.000px`，证据只支持指定缺口改善，不能宣称所有裁片全面变好。
- 8010：路径数保持 28/28；整体中位 Chamfer `5.316→5.2385px`，自动路径到源 Alpha 的目标口径为内侧约 1px。但最大 Chamfer `10.691→10.827px`，同样不能外推为全局无回归。

## 最终门禁

当前唯一 P1 F-01 已关闭，F-02 为 open P2；门禁脚本对当前 `critic.json` 返回 `PASS`。因此本轮独立 Judge 裁决为 **PASS**。

本裁决仅表示代码评审门禁通过。任务板已明确 P-09 继续保持“待验证”，仍需重启服务并由用户再次在 Photoshop 中确认；本文件不把该人工验证记为已完成。
