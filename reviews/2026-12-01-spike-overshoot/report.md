# 对抗性评审报告 · review-spike-overshoot-critic-r1-2026-12-01

- 范围：output/proposal-spike-overshoot-2026-12-01.md；output/proposer-spike-overshoot-2026-12-01.json；output/proposer-spike-probe-2026-12-01.py/.json；output/diagnosis-spike-overshoot-2026-12-01.md；src/plugin-service/app/curve_fit.py、psd_import.py、psd_export.py
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 2 · P2 5 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | output/proposal-spike-overshoot-2026-12-01.md:12 | 主因 C（用户打开旧导出文件）为过度推断：截图蓝线呈局部跨黑带的符号翻转，与旧文件整体外推约 11px、全程贴黑带的几何不符；提案未给出截图蓝线与 roundtrip-test.psd / final-roundtrip.psd 的任何坐标级一一对应。 | 已把 C 从主因降为待验证假设，不再驱动修复顺序；主因重判为 A（V 尖 3-4px 近邻零手柄点对形成折线，客观存在）+ B（描边沿矢量蒙版重绘放大视觉，机制存在、视觉未验证）的组合。用户重新导出与 PS 复核仅作验证，不作为把责任推回用户的结论。具体见 proposer-response.md §F-01。 |
| F-02 | P1 | fixed（已复核） | output/proposal-spike-overshoot-2026-12-01.md:55 | 提案 §2.2 的 merge_adjacent_zero_handle_pairs 按自身阈值会合并掉声明为“真角必须保留”的 64 号点（实际移除 64 与 65，83→81），与 §2.1:59、§2.4、§4 的“仅移除 65、61/64 保留”自述直接矛盾。 | 撤销原声明『64 必须保留』，改为『真角 61/63 必须保留』；修正算法增加显式真角集合排除（removed_id ∈ true_corner_ids 时跳过）并保留 turn<0.5 闸门。修正后完整代码见 proposer-response.md §F-02。 |
| F-04 | P2 | fixed（已复核） | output/proposal-spike-overshoot-2026-12-01.md:14 | 用户明确要求“专家们研究探讨解决”，提案却把主因推给旧文件并要求用户重新导出复核，A 的视觉异常客观存在且已有可执行算法候选，仍以“几何凸出未复现”为由不实施，未交付任何可验证的修复。 | 交付最小可实施修复：在 curve_fit.py:462 后调用修正后的 merge_adjacent_zero_handle_pairs；新增两条断言与曲线越界断言；回滚判据为任一验收阈值越界（真角丢失、曲线 outside>3px、锚点>90、闭环>0.0005px）。本提议者不改 src/，实施与独立评审按门禁流程执行。 |
| F-05 | P2 | fixed（已复核） | output/proposal-spike-overshoot-2026-12-01.md:137 | B 的排除缺乏当前代码两态证据；PS 打开导出 PSD 后描边随矢量蒙版重绘是否使用户仍看到“超出”未在本机验证，仅列为开放问题，不足以支撑“B 不是主因”的结论。 | 已补做当前代码描边 ON/OFF 两态：路径几何不随描边开关变化，故『识别受描边影响』被证伪；但『PS 打开后描边沿矢量蒙版重绘是否仍让用户看到超出』本机无法渲染，明确标注未验证并列为门禁阻塞项（需 PS 人工复核），不再写『B 非主因』。 |
| F-06 | P2 | fixed（已复核） | output/proposal-spike-overshoot-2026-12-01.md:172 | 文档化的“指定本地 XS 样本”验证命令无效：proposer JSON 的相对路径不存在，且 PSD_AUTO_SOURCE 只控制 2XL 的 SOURCE，不影响 V 尖稀疏测试使用的 SOURCE_XS。 | 撤销原 PSD_AUTO_SOURCE 命令；改为可运行命令 cd src/plugin-service && ./.venv/Scripts/python.exe ../../output/proposer-r2-local-xs-check-2026-12-01.py。该脚本复刻 V 尖稀疏/曲线断言并输出本地样本数据，不依赖硬编码 SOURCE_XS。 |
| F-07 | P2 | fixed（已复核） | output/proposer-spike-overshoot-2026-12-01.json:1 | 名为 proposer 的变更说明 JSON 不符合 adversarial-review.mjs 的 proposer 产物格式，无法作为 --proposer 参数参与门禁，按提议者 §7 的门禁流程执行会退出码 2。 | 本文件 reviews/2026-12-01-spike-overshoot/proposer.json 为合规 proposer 产物；原 output/proposer-spike-overshoot-2026-12-01.json 保留为方案摘要，不再作为 --proposer 参数传入。门禁命令见 proposer-response.md §F-07。 |
| F-03 | P2 | fixed（已复核） | src/plugin-service/tests/test_psd_contour_regression.py:191 | 新增验收口径“<8px 点对<=1”与现有 test_front_v_is_sparse 的“<15px 点对=0”语义冲突；提案 §5.2 要求改写该测试却未说明是放宽还是保留原断言。 | 规格：保留原 20px 局部窗口 <15px 点对=0 断言不放宽；新增独立 60px 局部窗口 <8px 点对<=1 断言，坐标单位统一为图层局部原始像素，尖心为锚点 62 [1341.5,1492.5]。当前样本新断言为 4 未达标，须由 F-02 合并后降为 1 才算达标。 |
