# -*- coding: utf-8 -*-
"""Unit tests for the visible-outline offset stage (plan v4 §1.3).

All fixtures are synthetic; the stroke stacks are described by fake layer
objects mirroring the psd-tools effects API used by read_regions.
"""
import math
import os
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.curve_fit import (  # noqa: E402
    offset_paths_to_visible_outline,
    visible_outline_reference,
)
from app.psd_import import visible_outline_offsets  # noqa: E402


class FakeEffect:
    def __init__(self, size, position, rgb):
        self.size = size
        self.position = type('P', (), {'name': position})()
        self.color = {b'Rd  ': rgb[0], b'Grn ': rgb[1], b'Bl  ': rgb[2]}


class FakeEffects:
    def __init__(self, effects, scale=100.):
        self.effects = effects
        self.scale = scale

    def find(self, _kind, enabled=False):
        return [e for e in self.effects if not enabled or getattr(e, 'enabled', True)]


class FakeLayer:
    def __init__(self, effects=None, parent=None, name='layer'):
        self.effects = effects
        self.parent = parent
        self.name = name


def rect_mask(h, w, y0, x0, y1, x1):
    m = np.zeros((h, w), np.uint8)
    m[y0:y1, x0:x1] = 255
    return m


def knot(x, y):
    return [float(x), float(y), float(x), float(y), float(x), float(y)]


def path_from_mask(m):
    """Single outer loop (clockwise, like cv2 outer contours) as zero knots."""
    ctr = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
              key=cv2.contourArea)
    ring = ctr.reshape(-1, 2)[::6]
    return [knot(x, y) for x, y in ring]


def band_of(m):
    band, band_dt, _labels, _lmap, _xy, _d, pad = visible_outline_reference(m > 127, 4.1667)
    return band, band_dt, pad


class StrokeStackTests(unittest.TestCase):
    def setUp(self):
        # Unit tests target the retained stroke-stack derivation itself;
        # the production switch (VISIBLE_OUTLINE_OFFSET_ENABLED) defaults to
        # False since the 2026-12-06 direction change, so enable it here.
        import app.psd_import as psi
        self._saved_switch = psi.VISIBLE_OUTLINE_OFFSET_ENABLED
        psi.VISIBLE_OUTLINE_OFFSET_ENABLED = True
        self.addCleanup(setattr, psi, 'VISIBLE_OUTLINE_OFFSET_ENABLED', self._saved_switch)

    def test_5xl_style_white_outside_black_outside(self):
        white = FakeLayer(FakeEffects([FakeEffect(3., 'OUTSIDE', (255, 255, 255))], scale=138.8889))
        black = FakeLayer(FakeEffects([FakeEffect(8., 'OUTSIDE', (0, 0, 0))], scale=138.8889), parent=white)
        piece = FakeLayer(None, parent=black, name='piece')
        inner, outer = visible_outline_offsets(piece)
        self.assertAlmostEqual(inner, 3 * 1.3888889, places=3)
        self.assertAlmostEqual(outer, 8 * 1.3888889, places=3)

    def test_4xl_style_white_inside_black_outside(self):
        white = FakeLayer(FakeEffects([FakeEffect(11., 'INSIDE', (255, 255, 255))]))
        black = FakeLayer(FakeEffects([FakeEffect(16., 'OUTSIDE', (0, 0, 0))], scale=277.7778), parent=white)
        piece = FakeLayer(None, parent=black, name='piece')
        inner, outer = visible_outline_offsets(piece)
        self.assertEqual(inner, 0.)
        self.assertAlmostEqual(outer, 16 * 2.777778, places=3)

    def test_center_branch(self):
        white = FakeLayer(FakeEffects([FakeEffect(10., 'CENTER', (255, 255, 255))]))
        black = FakeLayer(FakeEffects([FakeEffect(20., 'OUTSIDE', (0, 0, 0))]), parent=white)
        piece = FakeLayer(None, parent=black, name='piece')
        inner, outer = visible_outline_offsets(piece)
        self.assertAlmostEqual(inner, 5., places=6)
        self.assertAlmostEqual(outer, 20., places=6)

    def test_no_stroke(self):
        self.assertEqual(visible_outline_offsets(FakeLayer(None)), (0., 0.))

    def test_layer_self_stroke_falls_back(self):
        piece = FakeLayer(FakeEffects([FakeEffect(8., 'OUTSIDE', (0, 0, 0))]))
        self.assertEqual(visible_outline_offsets(piece), (0., 0.))


class ZeroOffsetTests(unittest.TestCase):
    def test_inner_zero_returns_paths_unchanged(self):
        m = rect_mask(64, 64, 16, 16, 48, 48)
        paths = [path_from_mask(m)]
        got = offset_paths_to_visible_outline(paths, m, 0.)
        self.assertIs(got, paths)

    def test_inner_zero_ignores_prepared_and_exclude(self):
        m = rect_mask(64, 64, 16, 16, 48, 48)
        paths = [path_from_mask(m)]
        got = offset_paths_to_visible_outline(paths, m, 0., prepared=m,
                                              exclude=np.ones(m.shape, bool))
        self.assertIs(got, paths)


class CornerArcTests(unittest.TestCase):
    def test_convex_corner_gets_arc_anchors_on_band(self):
        r = 4.
        m = rect_mask(96, 96, 16, 16, 80, 80)
        paths = [path_from_mask(m)]
        got = offset_paths_to_visible_outline(paths, m, r)
        pts = np.asarray([n[:2] for n in got[0]], float)
        # pushed corner target: the white corner (16,16) sits at the top-left;
        # the visible outline near it is an arc of radius r centered there.
        c = np.array([16., 16.])
        near = pts[np.linalg.norm(pts - c, axis=1) < r + 2.5]
        self.assertGreaterEqual(len(near), 3, 'arc needs endpoints + midpoint')
        band, _bd, pad = band_of(m)
        for p in near:
            x, y = int(round(p[0])) + pad, int(round(p[1])) + pad
            self.assertTrue(band[y, x] or band[y - 1, x] or band[y, x - 1],
                            'arc anchors must sit on the visible band: %s' % p)

    def test_straight_edge_anchor_offset_equals_inner_offset(self):
        m = rect_mask(96, 96, 16, 16, 80, 80)
        paths = [path_from_mask(m)]
        r = 4.1667
        got = offset_paths_to_visible_outline(paths, m, r)
        pts = np.asarray([n[:2] for n in got[0]], float)
        # right edge x=79: shifted anchors should sit at x ~= 79 + r + 0.5
        # (y window excludes the corner-arc anchors at both ends)
        right = pts[(pts[:, 0] > 60) & (pts[:, 1] > 18) & (pts[:, 1] < 78)]
        self.assertTrue(len(right))
        self.assertLess(float(np.std(right[:, 0])), 1.0, 'straight edge stays straight')
        self.assertGreater(float(right[:, 0].mean()), 79 + r - 1.0)
        self.assertLess(float(right[:, 0].mean()), 79 + r + 2.0)

    def test_alpha_frame_offset_not_output_frame(self):
        # A wrong-frame implementation (offset applied after scaling) would
        # leave alpha-frame displacement = inner/sx instead of inner.
        m = rect_mask(96, 96, 16, 16, 80, 80)
        r = 4.1667
        sx = 0.593
        got = offset_paths_to_visible_outline([path_from_mask(m)], m, r)
        pts = np.asarray([n[:2] for n in got[0]], float)
        right = pts[(pts[:, 0] > 60) & (pts[:, 1] > 18) & (pts[:, 1] < 78)]
        disp = float(right[:, 0].mean()) - 79.
        self.assertLess(abs(disp - r), 1.2,
                        'offset must be measured in the alpha frame')
        self.assertGreater(abs(disp - r / sx), 1.0,
                           'a post-scale offset would show inner/sx displacement')


class PadTests(unittest.TestCase):
    def test_reference_not_truncated_when_alpha_touches_border(self):
        # alpha fills the array to the edge; the d=inner isosurface must still
        # exist on all sides thanks to the pad (and no border kill).
        m = rect_mask(40, 40, 0, 0, 40, 30)  # touches top/bottom/left/right
        r = 4.1667
        band, band_dt, _labels, _lmap, _bxy, _d_out, pad = visible_outline_reference(m > 127, r)
        # isosurface at distance r above the top edge (row 0) must exist
        top_rows = np.nonzero(band[:, 20])[0]
        self.assertTrue(len(top_rows))
        self.assertLess(top_rows.min(), pad, 'band above the raster edge is legitimate')
        # and band must NOT sit on the alpha edge itself (old border-kill bug
        # replaced the true band with an artificial band at the alpha edge)
        self.assertFalse(band[pad, 20], 'no artificial band on the alpha edge')

    def test_doc_clip_excluded_side(self):
        # exclusion removes the reference band on that side; anchors there are
        # still shifted outward (documented behavior) but get no projection.
        m = rect_mask(64, 64, 16, 16, 48, 48)
        exclude = np.zeros(m.shape, bool)
        exclude[:, 40:] = True  # pretend everything right of x=40 is clipped
        r = 4.
        got = offset_paths_to_visible_outline([path_from_mask(m)], m, r,
                                              exclude=exclude)
        pts = np.asarray([n[:2] for n in got[0]], float)
        # left straight edge (x=16), y window excludes corner arcs and the
        # top/bottom edge anchors that also live at x < 30
        left_side = pts[(pts[:, 0] < 30) & (pts[:, 1] > 18) & (pts[:, 1] < 46)]
        self.assertTrue(len(left_side))
        self.assertLess(float(left_side[:, 0].max()), 16.0,
                        'non-clipped side still shifts outward')

    def test_sibling_union_produces_no_band(self):
        m = rect_mask(96, 96, 16, 16, 80, 40)   # left half piece
        sibling = rect_mask(96, 96, 16, 42, 80, 90)
        exclude = sibling > 0
        r = 4.
        band, _dt, _labels, _lmap, _xy, _d, pad = visible_outline_reference(m > 127, r, exclude)
        # band pixels must not appear inside the sibling area (padded frame)
        self.assertFalse(band[16 + pad:80 + pad, 42 + pad:90 + pad].any(),
                        'no visible band inside the sibling alpha union')


class BridgeZoneTests(unittest.TestCase):
    def _pocket_mask(self, w=26, depth=21, size=(160, 180)):
        """Piece with a V-shaped edge pocket (8831 type, 14~20 x 20~21).

        The piece keeps >=20px margin to the array border (like the
        production FIT_PAD=48 crop) so the close kernel's border frame
        cannot merge with the pocket fill component.
        """
        m = np.zeros(size, np.uint8)
        m[30:130, 20:170] = 255
        cx = size[1] // 2
        for dy in range(depth):
            half = int(round(w / 2 * (1 - dy / depth)))
            m[30 + dy, cx - half:cx + half + 1] = 0
        return m

    def _bridged_path(self, m):
        """Production-realistic input: the fitted path follows the
        notch-bridged alpha (plan §1.3 ⑧ 路径层桥接)."""
        from app.curve_fit import _bridge_small_edge_notches
        return path_from_mask(_bridge_small_edge_notches(
            (m > 127).astype(np.uint8) * 255))

    def test_v_pocket_stays_bridged(self):
        m = self._pocket_mask()
        r = 4.1667
        got = offset_paths_to_visible_outline([self._bridged_path(m)], m, r)
        pts = np.asarray([n[:2] for n in got[0]], float)
        # apex of the pocket at (90, 51): the pen must not dive into the pocket
        apex = np.array([90., 51.])
        d = float(np.min(np.linalg.norm(pts - apex, axis=1)))
        self.assertGreater(d, 8.0, 'pen keeps bridging across the V pocket')
        # and the pen never enters the pocket interior void (window-restricted:
        # the outward-offset pen legitimately lives in the outer background)
        win = np.zeros(m.shape, bool)
        win[30:52, 72:108] = True
        pvoid = ((m == 0) & win).astype(np.uint8)
        deep = (pvoid > 0) & (cv2.erode(pvoid * 255, np.ones((7, 7), np.uint8)) > 0)
        pen = np.zeros(m.shape, np.uint8)
        for i in range(len(pts)):
            a = pts[i]; b = pts[(i + 1) % len(pts)]
            steps = max(2, int(np.linalg.norm(b - a)))
            for t in np.linspace(0, 1, steps, endpoint=False):
                x, y = int(round(a[0] + (b[0] - a[0]) * t)), int(round(a[1] + (b[1] - a[1]) * t))
                if 0 <= x < m.shape[1] and 0 <= y < m.shape[0]:
                    pen[y, x] = 255
        self.assertFalse((pen[deep] > 0).any(), 'pen never enters the deep pocket void')

    def test_chord_void_flood_covers_deep_bay(self):
        """门襟式深折: a chord sags across a bay whose interior is far from
        white; the chord-void flood must merge the bay into the zone so
        projection/refinement cannot pull the pen into it (plan §1.2)."""
        from app.curve_fit import _flood_chord_voids
        m = self._pocket_mask()
        # widen into a 24x34 rectangular bay: beyond the notch-bridge limits,
        # so fit_mask stays raw and the XOR is empty there
        m[30:64, 78:102] = 0
        band, band_dt, _l, _lm, _bxy, d_out, pad = visible_outline_reference(
            m > 127, 4.1667)
        path = [knot(76, 30), knot(83, 36), knot(97, 36), knot(104, 30),
                knot(104, 60), knot(76, 60)]
        zone = np.zeros(m.shape, bool)
        zone = _flood_chord_voids([path], m > 127, d_out, pad, zone)
        self.assertTrue(zone[32 + pad:50 + pad, 80 + pad:100 + pad].any(),
                        'flood merges the bay interior into the zone')

    def test_prepared_none_xor_is_bridge_fill(self):
        # fit_mask = bridge(raw) != raw for a small fillable edge bite ->
        # XOR must be non-empty even without prepared (plan §1.2 / F-05)
        m = rect_mask(96, 96, 16, 16, 80, 80)
        m[16:23, 40:50] = 0     # isolated rectangular edge bite on the top edge
        from app.curve_fit import _bridge_small_edge_notches
        fit = _bridge_small_edge_notches((m > 127).astype(np.uint8) * 255) > 0
        self.assertTrue((fit ^ (m > 127)).any(),
                        'bridge fill areas produce a non-empty XOR even without prepared')


class GuardTests(unittest.TestCase):
    def test_zero_length_chords_do_not_break_normals(self):
        m = rect_mask(96, 96, 16, 16, 80, 80)
        ring = path_from_mask(m)
        ring.insert(5, knot(*ring[5][:2]))   # duplicate anchor -> zero chord
        got = offset_paths_to_visible_outline([ring], m, 4.)
        pts = np.asarray([n[:2] for n in got[0]], float)
        self.assertGreaterEqual(len(pts), 3)
        # right straight edge only (y window excludes corner arcs and the
        # top/bottom edge anchors that also live at x > 60)
        right = pts[(pts[:, 0] > 60) & (pts[:, 1] > 18) & (pts[:, 1] < 78)]
        self.assertLess(float(np.std(right[:, 0])), 0.8)

    def test_miter_cap_falls_back_to_band_point(self):
        # A very deep concave notch: miter distance would explode; the join
        # must fall back to a band point instead of an extreme spike.
        m = np.zeros((140, 140), np.uint8)
        m[10:130, 5:130] = 255
        m[10:80, 60:64] = 0        # narrow deep slit from the top edge
        paths = [path_from_mask(m)]
        got = offset_paths_to_visible_outline(paths, m, 4.)
        pts = np.asarray([n[:2] for n in got[0]], float)
        # no emitted point may be far above the piece top edge (spike guard)
        self.assertLess(float(pts[:, 1].min()), 8.0)
        self.assertGreater(float(pts[:, 1].min()), -2.0)

    def test_refinement_dedup_close_anchors(self):
        m = rect_mask(96, 96, 16, 16, 80, 80)
        got = offset_paths_to_visible_outline([path_from_mask(m)], m, 4.)
        pts = np.asarray([n[:2] for n in got[0]], float)
        d = np.linalg.norm(pts - np.roll(pts, 1, axis=0), axis=1)
        self.assertGreaterEqual(float(d.min()), 0.5, 'no near-duplicate anchors')


class ReferenceShapeTests(unittest.TestCase):
    def test_labels_map_to_band_pixels(self):
        m = rect_mask(64, 64, 16, 16, 48, 48)
        band, band_dt, labels, label_map, band_xy, _d, pad = visible_outline_reference(m > 127, 4.)
        by, bx = np.nonzero(band)
        self.assertEqual(len(band_xy), len(by))
        probe = np.array([30, 30])  # a point inside the piece
        lab = int(labels[probe[1] + pad, probe[0] + pad])
        self.assertTrue(0 < lab < len(label_map))
        tx, ty = band_xy[label_map[lab]]
        self.assertTrue(band[ty, tx])
        # distance consistency (band_xy and band_dt are both padded-frame)
        self.assertLess(abs(float(np.hypot(tx - (30 + pad), ty - (30 + pad)))
                            - band_dt[30 + pad, 30 + pad]), 1.5)


if __name__ == '__main__':
    unittest.main()
