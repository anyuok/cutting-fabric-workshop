import io,sys,gc,time,tracemalloc
sys.path.insert(0,'.')
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory
from app.psd_import import open_psd
from app.psd_export import _add_path_carrier,_paths_to_curves,_carrier_bounds

def run(W,H,label):
    d=PSDImage.new('RGB',(W,H))
    d.create_pixel_layer(Image.new('RGBA',(2000,2000),'white'),name='panel',left=10,top=10)
    r=io.BytesIO();d.save(r)
    with TemporaryDirectory() as td:
        p=Path(td)/'s.psd';p.write_bytes(r.getvalue())
        gc.collect();tracemalloc.start();t0=time.time()
        psd=open_psd(p)
        paths=[[[20,20],[600,20],[600,600],[20,600]]]
        curves=_paths_to_curves(paths,W,H)
        bounds=_carrier_bounds(paths,(W,H),(W,H))
        _add_path_carrier(psd,curves,'c',bounds)
        peak=tracemalloc.get_traced_memory()[1]/1e6
        el=time.time()-t0
        tracemalloc.stop()
        area=(bounds[2]-bounds[0])*(bounds[3]-bounds[1])/(W*H)
        print('%-16s %dx%d peak=%.0fMB time=%.2fs carrier_bounds=%s area_frac=%.4f%%'%(
            label,W,H,peak,el,bounds,area*100))

run(12598,7049,'DH1036-prod')
run(6299,6906,'6299x6906')
