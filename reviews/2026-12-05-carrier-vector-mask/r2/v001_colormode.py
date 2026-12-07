import io,sys
sys.path.insert(0,'.')
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory
from app.psd_export import annotate_psd,read_piece_paths
from psd_tools.api.numpy_io import get_color_channels

for mode in ('RGB','CMYK','GRAYSCALE','RGBA'):
    d=PSDImage.new(mode,(200,120))
    d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
    r=io.BytesIO();d.save(r);data=r.getvalue()
    with TemporaryDirectory() as td:
        p=Path(td)/'s.psd';p.write_bytes(data)
        try:
            ob=annotate_psd(p,[{'name':'panel','sourceLayerIndex':0,
                'paths':[[[20,20],[60,20],[60,60],[20,60]]]}],(200,120),[0])
        except Exception as e:
            print(mode,'EXC',type(e).__name__,e);continue
    src=PSDImage.open(io.BytesIO(data));out=PSDImage.open(io.BytesIO(ob))
    b=np.array(src.composite(force=True));a=np.array(out.composite(force=True))
    chg=int((b!=a).any(axis=-1).sum()) if b.shape==a.shape else 'SHAPE_DIFF %s %s'%(b.shape,a.shape)
    carriers=[l for l in out.descendants() if l.has_vector_mask()]
    c=carriers[0]
    arr=c.numpy()
    print(mode,'planes=',get_color_channels(out),'carrier_channels=',arr.shape,
          'alpha_min=',float(arr[...,-1].min()),'alpha_max=',float(arr[...,-1].max()),
          'changed_px=',chg,'bbox=',c.bbox)
    # also confirm per-source-layer pixel identity
    sl_src=[l for l in src.descendants() if not l.has_vector_mask()][0]
    sl_out=[l for l in out.descendants() if l.name=='panel'][0]
    same=np.array_equal(np.array(sl_src.topil()),np.array(sl_out.topil()))
    print('   source_layer_pixels_identical=',same,'readback_paths=',len(read_piece_paths(out,'panel',source_layer_index=0)))
