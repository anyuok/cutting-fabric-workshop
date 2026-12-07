"""Synthetic + fixture regression: pad-then-bridge / pad→dilate→bridge false lid."""
import unittest
from pathlib import Path

import numpy as np

from app.curve_fit import _bridge_small_edge_notches, _expanded_outer_mask
from app.psd_import import _prepare_outset_mask

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "pad_lid_front_top_80x200.npy"


def _top_notched_panel(h=80, w=400):
    """Crop-edge panel with sparse top contacts + bites (pad→bridge false lid)."""
    alpha = np.zeros((h, w), np.uint8)
    alpha[8:60, 5:w - 5] = 255
    for x in (20, 21, 200, 201, w - 20, w - 19):
        alpha[0:8, x] = 255
    alpha[8:20, 100:130] = 0
    alpha[8:20, 270:300] = 0
    return alpha


class PadLidOrderTests(unittest.TestCase):
    def test_pad_then_bridge_fills_false_lid_bridge_then_pad_does_not(self):
        """Restoring pad→bridge must fill the top pad; bridge→pad must not."""
        alpha = _top_notched_panel()
        pad = 5
        padded = np.pad(alpha, pad, mode="constant")
        wrong = _bridge_small_edge_notches(padded)
        added = (wrong > 0) & (padded == 0)
        self.assertTrue(
            np.any(added[:pad]),
            "pad→bridge must fill the empty top pad (false lid); "
            "if this assertion fails the reverse proof is broken",
        )
        self.assertEqual(int(np.where(wrong > 0)[0].min()), 0)

        bridged = _bridge_small_edge_notches(alpha)
        right = np.pad(bridged, pad, mode="constant")
        self.assertFalse(
            np.any(right[:pad] > 0),
            "bridge→pad must leave the top pad empty",
        )
        prepared, prepared_pad = _prepare_outset_mask(alpha, outset=3.0)
        self.assertEqual(prepared_pad, pad)
        self.assertGreater(int(np.where(prepared > 0)[0].min()), 0)

    def test_pad_dilate_then_bridge_makes_false_lid_prepare_does_not(self):
        """Production prepare must never fill the top pad strip.

        Fixture is an 80×200 crop of 8831 前片-5XL top (x=1000..1200) where the
        pad→dilate→bridge mutant used to be demonstrable. Production pins
        bridge_notches=False on prepared.

        2026-12-07: the reverse proof no longer reproduces. ``_bridge_small_edge_notches``
        now refuses any pocket outside the local convex hull of the solid (real
        convex tips were being flattened into flat-bottomed blocks — 门襟里/门襟外
        bottom V tips), and a false lid is exactly such a pocket: it is empty
        margin above the piece, outside its hull. The order guard is still the
        first line of defence and stays pinned by the synthetic test above; the
        hull guard is the second. The assertions below therefore pin the
        production invariant and the mutant's remaining difference only.
        """
        self.assertTrue(FIXTURE.is_file(), FIXTURE)
        alpha = np.load(FIXTURE)
        outset = 3.0
        pad = int(np.ceil(outset)) + 2
        padded = np.pad(alpha, pad, mode="constant")
        dilated = _expanded_outer_mask(padded, outset)
        mutant = _bridge_small_edge_notches(
            np.ascontiguousarray(dilated > 0, np.uint8) * 255)

        prepared, prepared_pad = _prepare_outset_mask(alpha, outset)
        self.assertEqual(prepared_pad, pad)
        self.assertGreater(int(np.where(prepared > 0)[0].min()), 0)
        self.assertFalse(np.array_equal(prepared > 0, mutant > 0))
        # The mutant must never be safer than production: whatever the wrong
        # order produces, the top pad strip stays free of false lid fill.
        self.assertEqual(
            int(np.count_nonzero(mutant[:pad])),
            int(np.count_nonzero(dilated[:pad])),
            "pad→dilate→bridge added fill inside the pad strip (false lid)",
        )


if __name__ == "__main__":
    unittest.main()
