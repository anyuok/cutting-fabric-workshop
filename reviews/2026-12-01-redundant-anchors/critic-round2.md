# Round 2 Verification Log — isolated-critic-fast-2026-12-01

Date: 2026-12-01. Identity: `isolated-critic-fast-2026-12-01` (same CRITIC as round 1).
Scope: **only** re-check the two round-1 unclosed findings CRITIC-FAST-001 (P1) and
CRITIC-FAST-002 (P3). No new battlefields opened (see last section).

All commands run from `E:/Nine_Cats/tailoring-clothes-plugin-v2` (Git Bash) with Python
`src/plugin-service/.venv/Scripts/python.exe` unless noted.

---

## Step 1 — `git diff -- src/plugin-service/app/psd_import.py src/plugin-service/tests/test_psd_contour_regression.py`

Result: diff shown in full (0 exit). Key RDP fix inside `_prune_redundant_anchors.rdp()`:

```
-                    deviation=abs(cross(chord,relative))/length   # (round-1 form, infinite-line distance)
+                    # Distance to the *segment*, not the infinite chord line.
+                    t=np.clip(relative@chord/(length*length),0.,1.)
+                    deviation=np.linalg.norm(relative-t[:,None]*chord[None,:],axis=1)
```

Confirmed on-disk lines (`src/plugin-service/app/psd_import.py`):
- `:299` comment "Distance to the *segment*, not the infinite chord line."
- `:303` `t=np.clip(relative@chord/(length*length),0.,1.)` → **CLAMPED projection (t in [0,1])**
- `:304` `deviation=np.linalg.norm(relative-t[:,None]*chord[None,:],axis=1)` → **point-to-SEGMENT distance**

New test confirmed present in the diff: `test_out_and_back_narrow_protrusion_is_not_erased`
(`src/plugin-service/tests/test_psd_contour_regression.py:555`), building path
`[(0,0),(200,0),(200,.5),(100,.5),(100,60),(0,60)]`, asserting max
original-point-to-kept-polyline `<=1.0` and the 200px tip kept.

**Verdict Step 1: clamped projection + point-to-segment distance + new test all present.**

## Step 2 — `src/plugin-service/.venv/Scripts/python.exe output/repro-rdp-segment-bug-2026-12-01.py`

Actual output:
```
narrow_protrusion: original=6 kept=5 max_point_to_final_polyline=0.500px anchors=[[0.0, 0.0], [200.0, 0.0], [100.0, 0.5], [100.0, 60.0], [0.0, 60.0]]
out_and_back_slit: original=8 kept=7 max_point_to_final_polyline=0.400px anchors=[[0.0, 0.0], [100.0, 0.0], [100.0, 90.0], [100.4, 0.0], [200.0, 0.0], [200.0, 60.0], [0.0, 60.0]]
```
- `narrow_protrusion max_point_to_final_polyline = 0.500px` → **<=1.0px**, down from the
  round-1 value **100.001px**.
- The 200px tip `[200.0, 0.0]` is **kept** (kept=5, was kept=4 in round 1).
- Out-and-back slit also kept (`0.400px`).

**Verdict Step 2: CRITIC-FAST-001 geometry defect is gone.**

## Step 3 — `cd src/plugin-service && .venv/Scripts/python.exe -m unittest tests.test_psd_contour_regression.RedundantAnchorPruningTests -v`

Actual output:
```
test_out_and_back_narrow_protrusion_is_not_erased ... ok
test_real_corner_and_curved_arc_are_kept ... ok
test_straight_run_sibling_knots_and_half_pixel_stairs_are_removed ... ok
test_xs_export_prunes_sibling_knots_without_adding_stairs ... ok
----------------------------------------------------------------------
Ran 4 tests in 5.399s
OK
```
**4 tests OK, none skipped** (the XS test also ran, not gated off here).

## Step 4 — FRESH post-fix verification logs (all read, no regression)

- `output/validate-polish-final-2026-12-01.log`: `Ran 55 tests ... OK`;
  `anchor_out>0.5=0` in every region; TOTAL `pen_out>1` = **31 (XS) / 55 (2XL) / 19 (54MB nest)**,
  matching the expected 31/55/19.
- `output/measure-smoothness-final-2026-12-01.log`: `Ran 55 tests ... OK`;
  `duplicates=0` on all three production PSDs; `stair_edges=0` on all three harness reads.
- `output/rerun-all-2026-12-01.log`: parsed all JSON lines deterministically →
  `files 51`, `pass_true 50`, `pass_false 1` (the known 5XL.tif, `reached_0_90=13/17`),
  `errors_nonnull []` (no errors), `reached_sum 336` / `reference_sum 340` → **336/340 pieces**.
- `output/per-file-regression-check-2026-12-01.log`: `baseline_files 51 final_files 51`,
  `per_file_regressions 0 []`, `improved_files 4`.

**Verdict Step 4: no regression; aggregate expectations all met.**

## Step 5 — `reviews/2026-12-01-redundant-anchors/proposer.json`

Read. Two `responses` entries keyed `CRITIC-FAST-001` / `CRITIC-FAST-002`; both accept the
findings. Response texts copied verbatim into `critic.json`.

---

## Why each finding is now closed

- **CRITIC-FAST-001 (P1)**: the root cause (RDP measured distance to the infinite chord
  line, so out-and-back protrusions projecting beyond a chord endpoint were silently
  dropped) is removed by the clamped `t∈[0,1]` projection + point-to-segment distance at
  `psd_import.py:303-304`. The deterministic repro that produced `100.001px` in round 1 now
  yields `0.500px` with the 200px tip retained. All 4 pruning tests pass and the fresh
  full-suite / 51-file reruns show no regression. → `status: fixed`, `verifiedBy` = critic identity.

- **CRITIC-FAST-002 (P3)**: the missing degenerate-case regression is now supplied by the
  hermetic `test_out_and_back_narrow_protrusion_is_not_erased`
  (`test_psd_contour_regression.py:555`), which directly builds the 200px narrow protrusion,
  asserts max original-point-to-kept-polyline `<=1.0` and tip retention, and has no external
  PSD / `skipUnless` dependency. It runs and passes among the 4 tests. → `status: fixed`,
  `verifiedBy` = critic identity.

## No new battlefield opened — explicit confirmation

Per the round-2 mandate I re-checked **only** CRITIC-FAST-001 and CRITIC-FAST-002. The diff
also contains other edits (paper-white gate `_is_paper_pattern`, smartobject fallback, wiring
of `_prune_redundant_anchors` at call sites); those were already inside round-1's declared
`target.scope` ("relaxed paper gate, and smartobject fallback") and are **not** new findings —
I did not audit them or raise any new issue. **No new P0/P1 (or any new finding) was found or
opened in round 2.** No new battlefields, so nothing to explain about a round-1 miss.

## Files written

- `reviews/2026-12-01-redundant-anchors/critic.json` — canonical critic document; 2 findings,
  both `fixed`, `verifiedBy="isolated-critic-fast-2026-12-01"`, original
  id/ruleId/severity/file/line/claim/evidence/repro/suggestion preserved verbatim.
- `reviews/2026-12-01-redundant-anchors/critic-round2.md` — this log.

Production code, tests, `proposer.json`, and all other files were **not** modified.
