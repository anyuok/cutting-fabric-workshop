# 8831 缺口与 8010 4XL 复杂边界第三轮修复提议

## 用户复测事实

- 8831 5XL：右帽一个缺口已修，另一个缺口仍被路径绕入。
- 8010 4XL：目标裁片的左下曲线和底部 V 角仍未贴合白色 Alpha 边界。
- 用户明确要求本轮最终由 Photoshop 人工回归；自动量测只作防回归门禁。

## 根因与最小修改

1. 8831 两个缺口分别为 `14×20px/185px` 与 `18×21px/192px` close pocket。旧 `_real_tip_apexes` 把它们误当真尖保护。三边包围/填充率覆盖会误吞 8831 XS 已确认的五个真尖，故撤销该方案。
2. 最终使用每个 pocket 自身的局部、旋转无关判据：低填充且最近角为凸角，或最开放一侧仍有 `>0.35` 实心比例时，不作为真尖保护。该阈值位于真实样本间隔内：XS 四个低填充真尖为 `0.115–0.25`，5XL 第二缺口为 `0.5556`。一个远处 pocket 不再改变另一个 pocket 的语义。
3. 显式 `protected_tips` 恢复为权威输入，任何形状启发式都不能覆盖。
4. 撤销 merged-nest 的统一 1px erosion。`_fit_pattern_paths(..., inset_edge=True)` 仅兼容旧调用，不移动几何目标；生产路径继续贴原始白色 Alpha，避免 8010 复杂曲线与 V 角整体内偏。
5. 不改接口、契约、前端、PSD 导出格式，不覆盖用户原 PSD。

## 验证证据

- 真实自动判定：8831 5XL 右帽 `protected_tips=[]`，两个缺口均完整桥接 `185/185`、`192/192`；`output/tests/artifacts/data/8831-5XL-r7-layer5-notch-candidates.json`。
- 历史真尖防回归：8831 XS 前片自动识别五点 `[[1114,620],[1567,620],[420,901],[2261,901],[264,3022]]`；完整 `read_regions` 导出后五点到最近锚点距离均约 `0px`；`output/tests/artifacts/data/8831-XS-r7-front-notch-candidates.json`。
- 新增真实/合成回归 `7/7`，桥接目标一致性 `2/2`；既有 PSD 四模块 `57/57 OK`，袖片内切回归通过。
- 8831 保持 `10/10` 路径，整体中位 Chamfer `3.0875px`，目标右帽 `2.965px`；`output/tests/artifacts/images/8831-5XL-r7-red-reference-green.json`。
- 8010 保持 `28/28` 路径；目标 auto-00/ref-18 中位 Chamfer `4.438px`，整体中位 `5.8905px`、最大 `11.585px`。只说明撤销内收后目标重新贴原始 Alpha，不宣称 28 片全部改善；`output/tests/artifacts/images/8010-4XL-r7-red-reference-green.json`。
- 一次宽泛 `unittest discover` 另暴露 3 个缺少 `torch` 的环境导入错误和 2 个与 PSD 无关的既有/时序失败；不计入本轮 PSD 门禁，也未被本轮改动掩盖。

## 评审与交付门禁

- Critic 重点检查 crop 边界、凸角分支、`opening_fraction` 分支和显式保护语义。
- Critic 无未关闭 P0/P1 后，由上下文隔离 Judge 独立裁决。
- 自动门禁通过后重启 8765；最终状态仍为“待用户 Photoshop 人工回归”，不把 P-09 标完成。
