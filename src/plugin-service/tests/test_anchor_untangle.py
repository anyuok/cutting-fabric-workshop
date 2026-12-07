# -*- coding: utf-8 -*-
"""Regression tests for Stage C (fold-back knot cleanup, 2026-12-06).

Background: Stage A/B insert corner/relay knots and only guard against
near-duplicates (<1.5px), so a raster-chasing 2-7px zig-zag of knots can sit
on top of the boundary (measured on the shipped 5XL sample: the collar
U-bottom left corner carried 7 anchors within 60px with 135/179-deg
fold-backs, the mirrored right corner 3 and none). Stage C deletes such a
knot when both chords are short (<=40px), the turn is >=120 deg, and the
drawn outline does not move further off the mask edge (neighbourhood
+0.1px, plus a local replacement-chord check that cannot be pinned by an
unrelated chord in the ball).

These tests pin the cleanup geometry and both deletion guards without
requiring a PSD fixture.
"""
import os
import sys
import unittest
from unittest.mock import patch

import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import curve_fit  # noqa: E402
from app.curve_fit import _chord_edge_max, _local_edge_max, _untangle_foldbacks  # noqa: E402

PAD = 8


def _edge_map(solid):
    pb = np.pad(np.ascontiguousarray(solid, np.uint8) * 255, PAD)
    out = cv2.distanceTransform(255 - pb, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    inn = cv2.distanceTransform(pb, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return np.where(pb > 0, inn, out)


def _nodes(pts):
    """Zero-handle 6-tuples, like the production mask paths."""
    return [[float(x), float(y)] * 3 for x, y in pts]


def _samples(nodes, step=1.0):
    a = np.asarray([n[:2] for n in nodes], float)
    out = []
    n = len(a)
    for i in range(n):
        p0, p1 = a[i], a[(i + 1) % n]
        m = max(2, int(np.ceil(float(np.linalg.norm(p1 - p0)) / step)) + 1)
        for t in np.linspace(0., 1., m):
            out.append(p0 + (p1 - p0) * t)
    return np.asarray(out)


def _max_edge(nodes, edge_map):
    pts = _samples(nodes)
    ix = np.clip(np.rint(pts[:, 0]).astype(int) + PAD, 0, edge_map.shape[1] - 1)
    iy = np.clip(np.rint(pts[:, 1]).astype(int) + PAD, 0, edge_map.shape[0] - 1)
    return float(edge_map[iy, ix].max())


class FoldbackCleanupTest(unittest.TestCase):
    def test_zigzag_on_straight_edge_is_removed(self):
        solid = np.zeros((120, 220), np.uint8) > 0
        solid[0:100, :] = True
        edge_map = _edge_map(solid)
        # bottom edge y=99 with a 2-4px fold-back: 110->108->112->105
        nodes = _nodes([(190, 99), (110, 99), (108, 97), (112, 99),
                        (105, 99), (20, 99)])
        before_edge = _max_edge(nodes, edge_map)
        out = _untangle_foldbacks(nodes, edge_map, PAD)
        self.assertLessEqual(len(out), len(nodes) - 2,
                             'the fold-back zig-zag was not removed: %s'
                             % ([n[:2] for n in out],))
        self.assertLessEqual(
            _max_edge(out, edge_map), before_edge + 0.1,
            'cleanup pushed the path further off the mask edge')
        # every remaining anchor sits on the straight bottom edge
        for n in out:
            self.assertAlmostEqual(n[1], 99.0, places=6)

    def test_replacement_chord_vetoes_deletion_despite_equal_local_max(self):
        nodes = _nodes([(5, 30), (25, 30), (35, 35), (22, 36),
                        (5, 36), (5, 80)])
        left, knot, right = nodes[1:4]
        trial = nodes[:2] + nodes[3:]
        edge = np.ones((100, 100), np.float32)
        edge[30 + PAD, 15 + PAD] = 5.0  # an unchanged chord pins the local peak
        edge[33 + PAD, 24 + PAD] = 3.0  # only the replacement chord crosses this
        center = np.asarray(knot[:2])
        self.assertEqual(_local_edge_max(nodes, center, edge, PAD), 5.0)
        self.assertEqual(_local_edge_max(trial, center, edge, PAD), 5.0)
        self.assertEqual(max(_chord_edge_max(left, knot, edge, PAD),
                             _chord_edge_max(knot, right, edge, PAD)), 1.0)
        self.assertEqual(_chord_edge_max(left, right, edge, PAD), 3.0)

        self.assertEqual(_untangle_foldbacks(nodes, edge, PAD), nodes)

    def test_batch_that_worsens_neighbourhood_falls_back_to_first_candidate(self):
        nodes = _nodes([(5, 30), (25, 30), (35, 35), (22, 36),
                        (55, 40), (73, 30), (83, 35), (70, 36),
                        (100, 50), (105, 100), (5, 100)])
        first, second = nodes[2], nodes[6]
        # The returning sides also turn back. Give them handles so only the
        # two forward tips are eligible and their deletion order is isolated.
        for index in (3, 5, 7):
            nodes[index][2] += 0.0001
        edge = np.ones((130, 130), np.float32)
        edge[35 + PAD, 83 + PAD] = 3.0  # old chord at the second tip
        edge[33 + PAD, 72 + PAD] = 3.0  # its replacement enters the first tip's radius
        without_first = [node for node in nodes if node != first]
        without_second = [node for node in nodes if node != second]
        without_both = [node for node in without_first if node != second]
        center_first = np.asarray(first[:2])
        center_second = np.asarray(second[:2])
        self.assertEqual(_local_edge_max(nodes, center_first, edge, PAD), 1.0)
        self.assertEqual(_local_edge_max(without_first, center_first, edge, PAD), 1.0)
        self.assertEqual(_local_edge_max(without_both, center_first, edge, PAD), 3.0)
        self.assertEqual(_local_edge_max(nodes, center_second, edge, PAD), 3.0)
        self.assertEqual(_local_edge_max(without_second, center_second, edge, PAD), 3.0)

        with patch.object(curve_fit, "_local_edge_max", wraps=_local_edge_max) as measured:
            self.assertEqual(_untangle_foldbacks(nodes, edge, PAD), without_both)
        first_region_trials = [
            call.args[0] for call in measured.call_args_list
            if np.array_equal(call.args[1], center_first)
        ]
        # Checking only the final nodes would miss unsafe batching: the
        # second deletion is also legal in a fresh round. Pin the fallback
        # recheck of the first-only path after the failed joint trial.
        self.assertIn(without_both, first_region_trials, "the unsafe batch was never checked")
        joint_trial = first_region_trials.index(without_both)
        self.assertIn(without_first, first_region_trials[joint_trial + 1:])

    def test_degenerate_sliver_is_not_nibbled_below_three_nodes(self):
        """A closed path needs >=3 nodes. A 3-node sliver is a fold-back at
        every vertex by the angle test; without the floor it would be deleted
        down to 1 node and exported as a zero-area sub-path (B-01)."""
        solid = np.zeros((40, 40), np.uint8) > 0
        solid[5:35, 5:35] = True
        edge_map = _edge_map(solid)
        nodes = _nodes([(20, 20), (22, 20), (21, 21)])
        out = _untangle_foldbacks(nodes, edge_map, PAD)
        self.assertGreaterEqual(len(out), 3)


if __name__ == '__main__':
    unittest.main()
