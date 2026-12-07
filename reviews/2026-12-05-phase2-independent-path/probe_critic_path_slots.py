"""Independent critic probe: path-resource slot allocation failure.

New file only; scratch PSDs are written under this review directory.
"""
import os
import sys
import traceback
from pathlib import Path as FsPath

sys.dont_write_bytecode = True
ROOT = FsPath(__file__).resolve().parents[2]
sys.path.insert(0, str(FsPath(ROOT) / "src" / "plugin-service"))

from psd_tools import PSDImage
from psd_tools.constants import Resource
from psd_tools.psd.image_resources import ImageResource
from psd_tools.psd.vector import Path, PathFillRule, InitialFillRule, ClosedPath, ClosedKnotUnlinked

from app.psd_export import annotate_psd

OUT_DIR = FsPath(__file__).resolve().parent
SCRATCH = OUT_DIR / "slot-occupied-source.psd"
SAMPLE = FsPath(ROOT) / "src" / "plugin-service" / "local_data" / "psd-sources" / "4fa83611efa8428daf948bf754e34382.psd"


def path_ids(psd):
    return sorted(i for i in (getattr(k, "value", k) for k in psd._record.image_resources.keys())
                  if isinstance(i, int) and 2000 <= i <= 2997)


for label, candidate in [
    ("exported-1203", FsPath(ROOT) / "output/tests/artifacts/exports/8831-5xl-exported-2026-12-03.psd"),
    ("fix", FsPath(ROOT) / "output/tests/artifacts/exports/8831-fix.psd"),
    ("downloads-5xl-18", FsPath(r"E:\Downloads\5XL (18).psd")),
]:
    try:
        psd = PSDImage.open(candidate)
        print("EXISTING_PATHS", label, path_ids(psd))
    except Exception as exc:
        print("EXISTING_PATHS", label, "OPEN_ERROR", type(exc).__name__, exc)

for value in (2000, 2009, 2010, 2997):
    try:
        print("RESOURCE_ENUM", value, Resource(value))
    except Exception as exc:
        print("RESOURCE_ENUM", value, type(exc).__name__, exc)

psd = PSDImage.open(SAMPLE)
w, h = psd.size
knots = [ClosedKnotUnlinked(preceding=(y / h, x / w), anchor=(y / h, x / w), leaving=(y / h, x / w))
         for x, y in [(10, 10), (60, 10), (60, 60), (10, 60)]]
blob = Path(items=[PathFillRule(), InitialFillRule(0),
                   ClosedPath(items=knots, operation=0, index=0)]).tobytes(padding=1)
psd._record.image_resources[2000] = ImageResource(key=Resource(2000), name="Existing", data=blob)
psd.save(SCRATCH)
print("SCRATCH_PATH_IDS", path_ids(PSDImage.open(SCRATCH)))

pieces = [{"name": "body-1", "sourceLayerIndex": 0,
           "paths": [[(10, 10), (60, 10), (60, 60), (10, 60)]]}]
try:
    annotate_psd(SCRATCH, pieces, (w, h), [0])
    print("ANNOTATE_WITH_OCCUPIED_SLOT OK")
except Exception as exc:
    print("ANNOTATE_WITH_OCCUPIED_SLOT ERROR", type(exc).__name__, exc)
    traceback.print_exc()
    sys.exit(1)

# Ten existing document paths occupy 2000..2009; psd-tools has no Resource(2010).
ten = PSDImage.open(SAMPLE)
ten._record.image_resources[2000] = ImageResource(key=Resource(2000), name="Existing", data=blob)
for occupied in range(2001, 2010):
    ten._record.image_resources[occupied] = ImageResource(
        key=Resource(occupied), name="Existing", data=blob)
ten_path = OUT_DIR / "ten-slots-occupied-source.psd"
ten.save(ten_path)
print("TEN_SLOTS_PATH_IDS", path_ids(PSDImage.open(ten_path)))
try:
    annotate_psd(ten_path, pieces, (w, h), [0])
    print("ANNOTATE_WITH_TEN_OCCUPIED_SLOTS OK")
except Exception as exc:
    print("ANNOTATE_WITH_TEN_OCCUPIED_SLOTS ERROR", type(exc).__name__, exc)
    sys.exit(0)
sys.exit(1)
