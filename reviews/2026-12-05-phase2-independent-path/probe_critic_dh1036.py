"""Independent critic probe: DH1036 export chain before/after candidate-1 change.

New file only. Reads the documented DH1036 sample read-only; writes outputs
under this review directory. No user Downloads file is written.
"""
import importlib.util
import os
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "plugin-service"))

AI = Path(r"E:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\1. 8010\款式2-1791516351893508766\DH1036-JS-218连帽+连体裤套装  面料A  XS+S+M+L+XL+XXL+3XL = 7套131.ai")
PSD = Path(r"E:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\1. 8010\款式2-1791516351893508766\未制作\XS.psd")
OUT_DIR = Path(__file__).resolve().parent

import app.ai_cutline_export as ace


def run(label, output_name, annotate=None):
    original = ace.annotate_psd
    if annotate is not None:
        ace.annotate_psd = annotate
    out = OUT_DIR / output_name
    try:
        result = ace.export_dh1036(AI, PSD, out)
        print(label, "OK", result)
        return True
    except Exception as exc:
        print(label, "ERROR", type(exc).__name__, str(exc))
        traceback.print_exc()
        return False
    finally:
        ace.annotate_psd = original


candidate_ok = run("CANDIDATE", "dh1036-candidate-output.psd")

spec = importlib.util.spec_from_file_location(
    "head_psd_export", str(OUT_DIR / "psd_export_head_reference.py"))
head = importlib.util.module_from_spec(spec)
spec.loader.exec_module(head)
baseline_ok = run("HEAD_BASELINE", "dh1036-head-baseline-output.psd", head.annotate_psd)

print("SUMMARY candidate_ok=%s head_baseline_ok=%s" % (candidate_ok, baseline_ok))
sys.exit(0 if (not candidate_ok and baseline_ok) else 2)
