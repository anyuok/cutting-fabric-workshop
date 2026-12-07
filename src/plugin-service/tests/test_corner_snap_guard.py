# -*- coding: utf-8 -*-
"""Regression tests for the corner-snap guard in reinforce_corner_anchors.

Background (2026-12-06 P0): the first guard required "the whole path must not
move more than 0.2px", which made every placket snap impossible (a snap moves
the knot onto the corner by construction). The second version tested
"distance to mask <= 1.5px over the WHOLE path", which silently disabled
snapping on any piece carrying a bridged notch chord elsewhere (measured:
front piece 3.162px, right sleeve 3.606, left sleeve 4.472) — a silent
failure that returns as soon as a new file pushes the placket reading past
the limit. The guard is now scoped to the two chords adjacent to the snapped
knot (the only geometry a zero-handle knot move can change).

These tests pin the two invariants:
1. the two fly-placket corners and the two front armhole corners keep a knot
   and a path within 1.5px of the corner (real 5XL sample, skipped when the
   source PSD is absent);
2. the guard scope stays local: a bridged notch elsewhere must not veto the
   snap, while a notch MOUTH corner must never be snapped onto (synthetic
   fixtures, no PSD needed).
"""
import io
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.curve_fit import reinforce_corner_anchors  # noqa: E402
from app.psd_import import read_regions              # noqa: E402

SRC_5XL = (r'E:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径'
           r'\4. 8831\款式1-1792648484524466607\未制作\5XL.psd')
# authorized real corners, DOCUMENT frame (same frame read_regions returns),
# from data/2026-12-06-real-corner-anchors.json (c1/c2)
CORNERS = {
    '门襟外-5XL': [(5491.0, 5628.0)],
    '门襟里-5XL 拷贝': [(6021.0, 5713.0)],
    '前片-5XL': [(39.0, 4983.0), (3247.0, 4983.0)],
}
TOL = 1.5


def _samples(paths, step=41):
    out = []
    for p in paths:
        a = np.asarray(p, float)[:, :2]
        n = len(a)
        for i in range(n):
            p0, p1 = a[i], a[(i + 1) % n]
            for t in np.linspace(0., 1., step, endpoint=False):
                out.append(p0 + (p1 - p0) * t)
    return np.asarray(out) if out else np.zeros((0, 2))


@unittest.skipUnless(os.path.exists(SRC_5XL), 'source 5XL.psd not available')
class RealCornerSnapTest(unittest.TestCase):
    """Guards against a silent snap failure on the shipped 5XL sample."""

    @classmethod
    def setUpClass(cls):
        with open(SRC_5XL, 'rb') as s:
            cls.imp = read_regions(io.BytesIO(s.read()))
        # read_regions returns paths in the SCALED document frame
        # (width/original_size); the corner list is in the original frame.
        cls.sx = cls.imp['width'] / cls.imp['original_size'][0]
        cls.sy = cls.imp['height'] / cls.imp['original_size'][1]
        cls.by_name = {}
        for r in cls.imp['regions']:
            if r.get('source') == 'alpha' and r['name'] in CORNERS:
                cls.by_name.setdefault(r['name'], r)

    def test_placket_and_front_corners_are_anchored(self):
        checked = 0
        for name, corners in CORNERS.items():
            reg = self.by_name.get(name)
            if reg is None:
                continue
            paths = [np.asarray(p, float)[:, :2] for p in reg['paths']]
            anchors = np.concatenate([p for p in paths if len(p)])
            smp = _samples(paths)
            for (dx, dy) in corners:
                c = np.array([dx * self.sx, dy * self.sy], float)
                da = float(np.linalg.norm(anchors - c, axis=1).min())
                ds = float(np.linalg.norm(smp - c, axis=1).min())
                self.assertLessEqual(
                    da, TOL,
                    '%s corner %s: corner_to_anchor=%.2fpx > %.1fpx (the snap '
                    'was silently disabled?)' % (name, (dx, dy), da, TOL))
                self.assertLessEqual(
                    ds, TOL,
                    '%s corner %s: corner_to_path=%.2fpx > %.1fpx'
                    % (name, (dx, dy), ds, TOL))
                checked += 1
        self.assertGreaterEqual(
            checked, 2, 'no placket/front corner was checked (regions missing)')


def _rect_with_notch(h=120, w=240, notch=(110, 130, 5)):
    """Rectangle with a small (20px wide, `depth` deep) notch on the top edge."""
    m = np.zeros((h, w), np.uint8)
    m[:, :] = 255
    x0, x1, depth = notch
    m[0:depth, x0:x1] = 0
    return m


def _pen(nodes):
    """Closed path in the OpenCV outer-loop orientation (negative oriented
    area): reinforce_corner_anchors skips loops with positive area (holes).
    Nodes carry zero handles as 6-tuples, like the production mask paths, so
    the pipeline may mix them with the knots it inserts."""
    pts = [[float(n[0]), float(n[1])] * 3 for n in nodes]
    pts = list(reversed(pts))
    return [pts]


class SnapGuardScopeTest(unittest.TestCase):
    """A bridged notch elsewhere must not veto the corner snap."""

    def test_snap_survives_bridged_notch_elsewhere(self):
        mask = _rect_with_notch()          # 20px wide, 5px deep notch
        y_bot, x_right = 119.0, 239.0
        # pen: rectangle outline, straight across the notch (bridged), with a
        # knot sitting 2.0px inside the bottom-right corner.
        nodes = [
            [1.0, 1.0], [119.0, 1.0], [131.0, 1.0], [x_right, 1.0],
            [x_right, y_bot - 2.0], [x_right - 2.0, y_bot], [1.0, y_bot],
        ]
        out = reinforce_corner_anchors(_pen(nodes), mask, max_inserts=4)
        anchors = np.asarray(out[0], float)[:, :2]
        corner = np.array([x_right, y_bot])
        da = float(np.linalg.norm(anchors - corner, axis=1).min())
        # the old whole-path guard vetoed every snap on such a piece (the
        # notch chord sits ~4px off the mask); the scoped guard must let the
        # corner be anchored (by snap or by Stage A insertion).
        self.assertLessEqual(
            da, 1.5, 'corner (%.0f,%.0f) not anchored (d=%.2fpx): the snap '
                     'was vetoed by the bridged notch elsewhere'
            % (x_right, y_bot, da))

    def test_notch_mouth_is_not_snapped(self):
        """No knot may land on a bridged notch mouth: the pen crosses it."""
        mask = _rect_with_notch(notch=(110, 130, 8))
        y_bot, x_right = 119.0, 239.0
        # knot 2.2px below the left mouth corner (110,8): inside the snap
        # window, so only the notch-mouth guard can keep it there
        nodes = [
            [1.0, 8.0], [110.0, 10.2], [132.0, 8.0], [x_right, 8.0],
            [x_right, y_bot], [1.0, y_bot],
        ]
        out = reinforce_corner_anchors(_pen(nodes), mask, max_inserts=4)
        anchors = np.asarray(out[0], float)[:, :2]
        for mouth in (np.array([110.0, 8.0]), np.array([129.0, 8.0])):
            self.assertGreater(
                float(np.linalg.norm(anchors - mouth, axis=1).min()), 1.5,
                'a knot was placed on the bridged notch mouth %s' % (mouth,))
        # the knot that started 2.2px below the left mouth must still be
        # there (nothing pulled it into the gap)
        self.assertLessEqual(
            float(np.linalg.norm(anchors - np.array([110.0, 10.2]),
                                 axis=1).min()), 0.6,
            'the knot near the notch mouth disappeared')


if __name__ == '__main__':
    unittest.main()
