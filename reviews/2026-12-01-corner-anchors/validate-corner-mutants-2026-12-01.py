"""Proposer evidence for CRITIC-CORNER-001 / -002 / -003.

Checks that the strengthened CornerReinforcementTests actually FAIL when the
implementation is a no-op or when each guard is disabled in memory. No src file
is touched. Run from anywhere with the repo venv python.
"""
import importlib.util
import inspect
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(r'E:\Nine_Cats\tailoring-clothes-plugin-v2')
sys.path.insert(0, str(ROOT / 'src' / 'plugin-service'))
import app.curve_fit as cf
from app.curve_fit import reinforce_corner_anchors as REAL

TEST = ROOT / 'src' / 'plugin-service' / 'tests' / 'test_psd_contour_regression.py'
spec = importlib.util.spec_from_file_location('tmod_corner_mutants', TEST)
tmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tmod)

SRC = inspect.getsource(REAL)


def make(src):
    ns = dict(cf.__dict__)
    exec(compile(src, '<mutant>', 'exec'), ns)
    return ns['reinforce_corner_anchors']


def run():
    suite = unittest.TestLoader().loadTestsFromTestCase(tmod.CornerReinforcementTests)
    res = unittest.TextTestRunner(verbosity=0, stream=io.StringIO()).run(suite)
    return [t.id().split('.')[-1] for t, _ in res.failures + res.errors]


mutants = [
    ('REAL', REAL),
    ('no-op (lambda paths,white: paths)', lambda paths, white: paths),
    ('guard_off: hole/oriented check disabled',
     make(SRC.replace('oriented=True)>0:', 'oriented=True)>1e18:'))),
    ('outward_relaxed: max_outward 1 -> 2 (P1 regression)',
     make(SRC.replace('max_outward=1.', 'max_outward=2.'))),
    ('dedupe_by_chord: (k,round(t,2)) -> (k,0) (CRITIC-003 regression)',
     make(SRC.replace('key=(k,round(t,2))', 'key=(k,0)'))),
    ('maxpeak_off: deep pocket allowed',
     make(SRC.replace('if not (min_peak<peak<=max_peak):continue',
                      'if not (min_peak<peak<=1e9):continue'))),
    ('no_net_improvement: pocket-shrink guard removed',
     make(SRC.replace('if float(trial_dt[comp].max())>=peak-0.1:continue',
                      'if False:continue'))),
]

print('REAL failures:', run(), flush=True)
for name, fn in mutants:
    if name == 'REAL':
        continue
    tmod.reinforce_corner_anchors = fn
    print(f'{name}: failures {run()}', flush=True)
tmod.reinforce_corner_anchors = REAL
print('DONE', flush=True)
