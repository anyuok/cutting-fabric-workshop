# Critic fast verification log — 2026-12-01 redundant anchors

Role: isolated CRITIC, no proposer self-assessment used. Review scope: `src/plugin-service/app/psd_import.py` and `src/plugin-service/tests/test_psd_contour_regression.py` only. The parallel workstream is excluded: `git diff --stat` shows `src/plugin-service/server.py` and `src/plugin-web/app/{feedback.js,index.html,main.js}`; `git status --short` shows untracked `src/plugin-service/app/ai_cutline_route.py`, `src/plugin-service/tests/test_ai_cutline_route.py`, `src/plugin-web/app/ai_cutline.js`, plus `docs/07-计划/插件实现任务板-v0.1.md`. Those files were not reviewed.

## 1. Diff and source/test lines

`git diff -- src/plugin-service/app/psd_import.py src/plugin-service/tests/test_psd_contour_regression.py` showed: `_is_paper_pattern` changed from `.96` plus a `贴布` name exception to `.90` plus a Chinese `二维码` name exclusion; `_prune_redundant_anchors` added; `l.kind=='pixel'` widened to `('pixel','smartobject')`; two production call sites added; three new regression tests added. Source read with real line numbers:

- `src/plugin-service/app/psd_import.py:64-75`: `_is_paper_pattern`; `:72-75` are the new filter.
- `src/plugin-service/app/psd_import.py:225-339`: `_prune_redundant_anchors`.
- `src/plugin-service/app/psd_import.py:249-254`: 13-point rounded `chord_escape`.
- `src/plugin-service/app/psd_import.py:263-265`: zero-handle `flat` mask; `:269-271` protects non-flat nodes and neighbours.
- `src/plugin-service/app/psd_import.py:279-283`: fallback adds two protected splits; `:286-321` RDP; `:328-329` returns the original path when dedup result has fewer than three anchors.
- `src/plugin-service/app/psd_import.py:379`: smartobject fallback; `:397`: `_is_paper_pattern` gate; `:412` and `:426`: pruning with `piece_white` / `crop_white`.
- `src/plugin-service/app/psd_import.py:342-352` and `:438`: unchanged region/path dictionary shape.
- `src/plugin-service/tests/test_psd_contour_regression.py`: file length `611`; new class starts at `:487`; tests at `:517`, `:539`, `:591`; `_straight_stairs` at `:555-588`; `@unittest.skipUnless` at `:590`; strict XS assertions at `:605-608`.

Call-site index command output:

```text
64: def _is_paper_pattern(name,light):
225: def _prune_redundant_anchors(paths,white=None,tolerance=1.,escape_slack=0.):
379:         if not paths and not background_layer and not l.is_group() and l.kind in ('pixel','smartobject') and l.is_visible():
397:                 if area>=min_piece and min(raster.size)>=24 and area<w*h*.95 and _is_paper_pattern(l.name,light):
407:                             piece_white=opaque[y0:y0+piece.shape[0],x0:x0+piece.shape[1]]
412:                             piece_paths=_prune_redundant_anchors(piece_paths,piece_white)
424:                         crop_white=opaque[y0:y1,x0:x1]
426:                         paths=_prune_redundant_anchors(paths,crop_white)
```

`git diff --stat` actual output:

```text
 ...任务板-v0.1.md |   4 +
 src/plugin-service/app/psd_import.py               | 145 ++++++++++++++++++++-
 src/plugin-service/server.py                       |   2 +
 .../tests/test_psd_contour_regression.py           | 126 +++++++++++++++++-
 src/plugin-web/app/feedback.js                     |   2 +-
 src/plugin-web/app/index.html                      |   2 +-
 src/plugin-web/app/main.js                         |   2 +-
 7 files changed, 272 insertions(+), 11 deletions(-)
```

## 2. Deterministic evidence already produced (not re-run)

### `output/validate-polish-final-2026-12-01.log` (45 lines)

```text
  TOTAL anchor_out>0.5=0 anchor_out>2=0 pen_out>1=31 pen_max=2.24
  TOTAL anchor_out>0.5=0 anchor_out>2=0 pen_out>1=55 pen_max=10.77
  TOTAL anchor_out>0.5=0 anchor_out>2=0 pen_out>1=19 pen_max=1.41
Ran 54 tests in 63.766s
OK
### TESTS run=54 failures=0 errors=0
```

Per-region lines showed `anchor_out>0.5= 0` and `>2= 0` for every XS, 2XL and nest region. The 2XL `pen_max=10.77` is on `袋-2XL`; it also appears in the no-prune baseline, so it is not introduced by pruning.

### `output/baseline-no-prune-hug-2026-12-01.log` (40 lines)

```text
  TOTAL anchor_out>0.5=0 anchor_out>2=0 pen_out>1=19 pen_max=2.24
  TOTAL anchor_out>0.5=0 anchor_out>2=0 pen_out>1=58 pen_max=10.77
  TOTAL anchor_out>0.5=1 anchor_out>2=0 pen_out>1=3 pen_max=1.41
```

Baseline versus final: XS `pen_max=2.24` in both; 2XL `pen_max=10.77` in both; nest `pen_max=1.41` in both; final improves the one baseline `anchor_out>0.5=1` to zero. No >3px outside excursion attributable to pruning was demonstrated.

### `output/measure-smoothness-final-2026-12-01.log` (13 lines)

```text
XS.psd {"anchors": 459, "duplicates": 0, "near": 15, "half_steps": 1, "regions": 10, "skipped": 7}
3XL.psd {"anchors": 683, "duplicates": 0, "near": 1, "half_steps": 14, "regions": 24, "skipped": 102}
2XL.psd {"anchors": 750, "duplicates": 0, "near": 17, "half_steps": 27, "regions": 14, "skipped": 6}
XS.psd {"anchors": 459, "duplicates": 0, "near": 15, "half_steps": 1, "stair_edges": 0, "regions": 10}
3XL.psd {"anchors": 683, "duplicates": 0, "near": 1, "half_steps": 14, "stair_edges": 0, "regions": 24}
2XL.psd {"anchors": 750, "duplicates": 0, "near": 17, "half_steps": 27, "stair_edges": 0, "regions": 14}
Ran 54 tests in 60.781s
OK
### TESTS run=54 failures=0 errors=0
```

The raw `half_steps` count is not the straight-edge `stair_edges` metric; all production harness `stair_edges` are zero.

### `output/per-file-regression-check-2026-12-01.log` (7 lines)

```text
baseline_files 51 final_files 51
per_file_regressions 0 []
improved_files 4
   ('1. 8010\\款式3-1791972912173202480\\未制作\\绳子\\4XL.psd', 1, 1)
   ('3. 8837\\款式1-1793064833637504145\\未制作\\3XL.psd', 8, 1)
   ('3. 8837\\款式1-1793064833637504145\\未制作\\XS.psd', 9, 1)
   ('4. 8831\\款式2-1794464725272577160\\未制作\\罗纹拼版\\M.psd', 3, 1)
```

### Lightweight proof scripts, actually run with `src/plugin-service/.venv/Scripts/python.exe`

```text
=== metric equivalence proof ===
compared=320 mismatches=0
=== escape guard proof ===
prune_calls=10 anchors_guard_on=459 anchors_guard_off=442
shortcuts_blocked_by_guard=17
```

`_straight_stairs` is behaviourally identical to the report's `straight_stairs` on 320 paths. The escape guard is active and blocks 17 shortcuts; guard ON retains 459 XS anchors, guard OFF 442.

### `output/scan-paper-gate-2026-12-01.txt`

`head -n 60` showed only `SKIP` rows: repeated `贴二维码` / `二维码` at `light=0.9451` / `light=0.5412`, plus `SKIP light=0.9590 area=3181185 kind=pixel 图层 1` in two paths. Full-file parse output:

```text
lines 178 first_tokens Counter({'SKIP': 158, 'OPENFAIL': 16, 'PASS': 4})
kinds {'pixel': 154, 'smartobject': 8}
inband_0.90_to_0.96_count 98
inband_unique [(0.9204, 'pixel', '袖叉'), ... (0.959, 'pixel', '图层 1'), (0.9599, 'pixel', '上领2')]
```

PASS rows with real line numbers:

```text
113: PASS light=0.9428 area=   173036 kind=pixel       贴布-XS ...
116: PASS light=0.9428 area=   173036 kind=pixel       贴布-XS ...
117: PASS light=0.9466 area=   172312 kind=pixel       贴布-5XL ...
119: PASS light=0.9466 area=   172312 kind=pixel       贴布-5XL ...
```

All eight `kind=smartobject` rows are `二维码` with `light=0.0265`, lines 157-164. `output/scan-paper-gate-2026-12-01.py` prints `SKIP` for `_is_paper_pattern(...) == False`, `PASS` for True, and omits `light>=.96`; the 16 `OPENFAIL` rows are TIF ColorMode errors. No PASS row is a point mark, buttonhole or background frame. The generic `图层 1` at 0.959 is `SKIP`, not PASS, under the observed name-based QR exclusion / light computation. No finding was invented for a corpus candidate that was not observed.

### `contracts/review-findings.schema.json`

Observed required top-level fields: `reviewId`, `role`, `identity`, `findings`; `role` enum `proposer|critic|judge`; finding required fields `id`, `ruleId`, `severity`, `file`, `line`, `claim`, `evidence`, `status`; severity enum `P0|P1|P2|P3`; status enum `open|fixed|rejected|false_positive|accepted_risk|advisory`; `line` is integer >=1. `target` is optional object. `critic-fast.json` conforms to these observed constraints.

## 3. Adversarial probes and observed outputs

Targeted probes used the specified interpreter, imported `app.psd_import`, and did not re-run heavy jobs:

```text
len<4: 3
all_collinear_closed_loop: 4 unchanged True
white=None anchors 4 max_point_distance 0.5
white=all_zero anchors 4 max_point_distance 0.5
white=all_255 anchors 4 max_point_distance 0.5
curved_arc anchors 6 maxdist 0.939
sharp_V anchors 4 apex_kept True
nonflat_node_preserved True anchors 5
spike_white_none anchors 5 max_point_distance 90.0 final [[0.0, 0.0], [10.0, 1.0], [10.0, 0.0], [10.0, 60.0], [0.0, 60.0]]
spike_white_matching_slit anchors 5 max_point_distance 90.0 final [[0.0, 0.0], [10.0, 1.0], [10.0, 0.0], [10.0, 60.0], [0.0, 60.0]]
```

Stronger simple, non-self-intersecting polygon probe:

```text
simple_polygon_white_none anchors 4 max_point_distance 100.001 final [[0.0, 0.0], [100.0, 0.5], [100.0, 60.0], [0.0, 60.0]]
simple_polygon_white_boundary anchors 4 max_point_distance 100.001 final [[0.0, 0.0], [100.0, 0.5], [100.0, 60.0], [0.0, 60.0]]
```

The simple polygon is `[(0,0),(200,0),(200,0.5),(100,0.5),(100,60),(0,60)]`. Its two long interior points lie within 1px perpendicular to the infinite line from `(0,0)` to `(100,0.5)`, but their projection is beyond the chord endpoint. `src/plugin-service/app/psd_import.py:299` uses unclamped cross-product distance, and `:307` therefore accepts the shortcut with default `tolerance=1.`. The production white guard does not block it because the shortcut lies on the white boundary. `src/plugin-service/app/curve_fit.py:683` uses `cv2.findContours(..., cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)`, so narrow outer/hole contour runs are plausible inputs; `src/plugin-service/app/psd_import.py:412` and `:426` always pass a white mask in production. This is the blocking P1 finding.

Additional environment probes:

```text
SOURCE_XS_EXPR Path(r'e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\未制作\XS.psd')
SOURCE_XS_is_file True e:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\未制作\XS.psd
mask_paths_def_line 671
683:     curves,hierarchy=cv2.findContours(binary,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
697:             drop_short_folds=bridge_notches,
```

## 4. Attack hypotheses disproved or bounded

- **`len(path)<4` / small loops:** returns 3 anchors unchanged. No crash; no finding.
- **`keep` stays all-False / silent no-op:** `rdp` sets both endpoints at `src/plugin-service/app/psd_import.py:288`; `protected` fallback ensures at least two splits at `:279-283`; the split loop calls `rdp` at `:312-321`. `keep` cannot remain all-False for `count>=4`. The all-collinear probe returns the original path only through `len(deduped)<3` at `:328-329`; this is a degenerate safety fallback, not a silent pruning success.
- **Single protected index:** fallback at `:279-282` adds leftmost/rightmost or midpoint when all x are equal; no one-split RDP was observed.
- **`white=None`, all-zero, all-255:** staircase collapses to 4 anchors with `max_point_distance 0.5` in all three cases. All-zero leaves `outside=None` because `binary.any()` is false; there is no white piece to guard, so no demonstrated defect.
- **Non-zero Bezier handles:** `flat` at `:263-265` and protected neighbours at `:269-271` preserved the tested non-flat node and its original handle values; probe `nonflat_node_preserved True anchors 5`.
- **RDP drops curved arc / sharp corner:** synthetic 5px arc kept 6 anchors with `maxdist 0.939`; V apex kept. The new `test_real_corner_and_curved_arc_are_kept` is consistent. However, a simple narrow protrusion is dropped; see P1.
- **Coarse 13-sample guard permits >3px outside excursions:** not demonstrated on the supplied evidence. Final XS max 2.24px and nest max 1.41px equal the no-prune baseline; 2XL max 10.77px also equals baseline and is a pre-existing `袋-2XL` ink cap. `anchor_out>0.5=0` everywhere in final validation; `per_file_regressions 0 []`; guard proof shows `shortcuts_blocked_by_guard=17`. Sampling remains a theoretical residual risk, but no evidence-backed finding was opened.
- **Relaxed paper gate admits point marks / buttonholes / background frames:** scan PASS rows are only four `贴布-XS` / `贴布-5XL`; point marks, buttonholes and background frames do not appear as PASS rows. QR smartobjects are `SKIP` at `light=0.0265`; the Chinese `二维码` exclusion also covers the observed 0.9287/0.9345/0.9451 QR rows. No corpus-based finding.
- **Smartobject fallback admits non-paper smart objects:** all observed smartobject rows are QR with `light=0.0265`, skipped by name and whiteness; `_is_paper_pattern` remains applied at `:397` along with area and transparency gates. No corpus-based finding.
- **Three new tests falsifiable:** `test_straight_run_sibling_knots_and_half_pixel_stairs_are_removed` fails on a no-op or on over-pruning corners; `test_real_corner_and_curved_arc_are_kept` would fail if the arc were flattened or V apex removed, although it alone would pass a no-op (the paired first test catches no-op); `test_xs_export_prunes_sibling_knots_without_adding_stairs` is active here because `SOURCE_XS_is_file True` and has strict assertions at `:605-608`. `_straight_stairs` equivalence is proven by `compared=320 mismatches=0`. The suite still misses the simple narrow protrusion (P3), and the production test skips on machines without the external PSD due to `:590`.

## 5. Seven review dimensions

1. **Correctness:** P1 blocking finding: unclamped perpendicular RDP distance can erase a 200px narrow protrusion even with the production white guard. P3: added tests do not cover that geometry.
2. **Data/tenant:** N/A. `_prune_redundant_anchors` and `_is_paper_pattern` operate on local NumPy/OpenCV arrays and a layer-name string; no tenant identifier, database, cross-tenant query, or persistence is present.
3. **Concurrency/consistency:** N/A. The function allocates local `outside`, `result`, `keep`, `protected`, and `nodes`; it does not mutate globals or share state. No transaction, cache, or lock consistency issue exists.
4. **Contract:** No schema/contract finding. `_append_region` still stores the same six-number path nodes at `:342-352`, and `read_regions` still returns the same dictionary keys at `:438`. The reviewed diff does not touch an exported-PSD writer. Region membership and anchor counts change semantically by design, but the exported path/region contract is unchanged.
5. **Security:** N/A. No authentication, authorization, shell/dynamic execution, network, filesystem path derivation, or external tenant call is introduced. Untrusted PSD bytes are processed locally through numeric/OpenCV operations.
6. **Compatibility / rollback:** No finding. The local uncommitted change is reversible by reverting the reviewed diff; there is no migration, persisted schema, or new external dependency. It does not alter the exported PSD contract; it does alter output semantics (more eligible smartobject/paper layers, fewer anchors), which should be release-noted but is not a compatibility defect.
7. **Testability:** P3 finding above. Strengths: 54 tests OK in two logs, 320-path metric equivalence, active escape-guard proof, per-file zero regressions. Gaps: no hermetic narrow-protrusion test; production XS test is `skipUnless` an external absolute path.

## 6. Result

Findings by severity: P0=0, P1=1, P2=0, P3=1. Blocking: `CRITIC-FAST-001` (100.001px geometry loss from a simple narrow contour). Only the requested `critic-fast.json` and `critic-fast-notes.md` were written.
