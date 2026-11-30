"""Verify the user-approved sparse-corner workflow and its editable exports."""
import io,json,sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.composite.vector import draw_vector_mask

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.evaluation import mask_metrics
out=ROOT/'reference/frontend-sparse-acceptance';report=json.loads((out/'raw.json').read_text(encoding='utf-8'));project=json.loads((out/'project.json').read_text(encoding='utf-8'))
targets={r['part']:r['mask'] for r in json.loads((ROOT/'reference/independent-psd-check/manifest.json').read_text(encoding='utf-8'))['validation']}
assert report['requests']==[] and report['errors']==[]
assert len(project['pieces'])==2 and project['image'].startswith('data:')
for row in report['cases']:
    row.update(mask_metrics(np.array(Image.open(ROOT/row['prediction']).convert('L')),np.array(Image.open(targets[row['part']]).convert('L'))))
    assert len(row['points'])<=6 and row['iou']>=.9 and row['boundary_f1_2px']>=.85
psd=PSDImage.open(out/'pieces.psd');assert psd.size==(1000,1000)
assert {'原图','去背景图','裁片'}.issubset({l.name for l in psd})
layers={l.name:l for l in psd.descendants() if l.vector_mask}
assert len(layers)==2
source=np.array(Image.open(ROOT/'reference/independent-psd-check/image.png').convert('RGB'))
for row in report['cases']:
    layer=layers[row['name']];assert not layer.vector_mask.disabled and layer.mask is None
    assert layer.bbox==(0,0,1000,1000)
    # Full source pixels must remain available when the Photoshop path expands.
    assert np.array_equal(np.array(layer.topil().convert('RGB')),source)
    vector=(np.squeeze(draw_vector_mask(layer,viewport=(0,0,1000,1000)))>.5).astype(np.uint8)*255
    expected=np.array(Image.open(ROOT/row['prediction']).convert('L'))
    row['psd_vector_mask_iou']=mask_metrics(vector,expected)['iou'];assert row['psd_vector_mask_iou']>=.995
with ZipFile(out/'pieces.zip') as archive:
    files=[name for name in archive.namelist() if name.endswith('.png')];assert len(files)==2
    assert all(Image.open(io.BytesIO(archive.read(name))).size==(1000,1000) for name in files)
report.update(acceptance='User explicitly accepts sparse seam corners; this verifies guided cutting, not one-click semantic segmentation.',psd_editable=True,zip_images=2,portable_project=True)
(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pieces':[{k:r[k] for k in ('part','iou','boundary_f1_2px','psd_vector_mask_iou')} for r in report['cases']],'psd_editable':True,'zip_images':2,'portable_project':True},ensure_ascii=True,indent=2))
