# 对抗性评审报告 · xs-site-prereg-2026-12-05-critic

- 范围：任务 G：XS 门襟外站点判据阈值生成方法与预注册（候选）
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 2 · P3 1

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| XS-PREREG-001 | P1 | fixed（已复核） | output/tests/artifacts/data/newtask-xs/xs-site-preregistration.json:72 | 「跨尺码不可套用」的核心数值论证用错对照站点：拿 XS 门襟外噪声底 60.9202 比 5XL 门襟里阈值 47.9954 得 1.27×，却遗漏同站点 5XL 门襟外 max_run_px 噪声底 60.9236 / 阈值 64.9236。该例只能证明跨站点复制会失败，不能证明跨尺码不可套用；同站点对照反而几乎相等。 | - |
| XS-PREREG-003 | P2 | fixed（已复核） | output/tests/artifacts/data/newtask-xs/xs-site-preregistration.json:155 | 结论边界把 angle_error_deg 的 XS 噪声底一律列入「不能断言」，与已裁决的 B4C 纯相位控制对噪声底 27.1334° 矛盾，过度收窄可断言范围。 | - |
| XS-PREREG-002 | P2 | fixed（已复核） | output/tests/artifacts/scripts/diagnose_xs_site_prereg.py:175 | 自检脚本把上述错误对照固化成 PASS：只从 site_placket_inner 取 5XL 参考值并断言 ratio≈1.27，未检查 site_placket_outer 同站点冻结值，因此 17/17 全绿无法发现结论偏差。 | - |
| XS-PREREG-004 | P3 | fixed（已复核） | output/tests/artifacts/scripts/diagnose_xs_site_prereg.py:112 | amendment 完整性断言只比对硬编码 self_sha256，未重算 body 哈希；若 body 被改而 self_sha256 未同步，脚本仍会 PASS。 | - |
