"""Read-only critic verification of 5XL regression artifact (no overwrite)."""
import hashlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from psd_tools import PSDImage

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(r"E:\Nine_Cats_document\11.27 生产文件画路径\11.27 生产文件画路径\4. 8831\款式1-1792648484524466607\未制作\5XL.psd")
OUTPUT = ROOT / "output/tests/artifacts/exports/8831-5xl-independent-path-2026-12-05.psd"


def sha(layer):
    try:
        pil = layer.topil()
    except Exception:
        return None
    return None if pil is None else hashlib.sha256(pil.tobytes()).hexdigest()


src = PSDImage.open(SOURCE)
out = PSDImage.open(OUTPUT)
a = [sha(l) for l in src.descendants()]
b = [sha(l) for l in out.descendants()]
comparable = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x is not None and y is not None]
same = [i for i, x, y in comparable if x == y]
diff = [i for i, x, y in comparable if x != y]
print("LAYER_COUNT", len(a), len(b))
print("COMPARABLE", len(comparable), "SAME", len(same), "DIFF", diff)
print("SOURCE_IS_REAL_5XL", SOURCE.exists(), SOURCE.stat().st_size)
print("OUTPUT_PATH", OUTPUT)
sys.exit(0 if len(comparable) == 29 and not diff else 1)
