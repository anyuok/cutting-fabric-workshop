import io,sys
sys.path.insert(0,'.')
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory
from app.psd_export import annotate_psd
from app.reference import layer_paths

WORK=(300,400);DOC=(600,800);SX,SY=2.0,2.0
cases=[
  ('normal',[[10,15],[60,15],[60,90],[10,90]]),
  ('negative',[[-50,-40],[60,15],[60,90],[10,90]]),
  ('beyond',[[10,15],[600,15],[600,900],[10,90]]),
  ('way_beyond',[[10000,10000],[20000,10000],[20000,20000],[10000,20000]]),
  ('handles_out',[[10,15,-900,-900,900,900],[60,15],[60,90],[10,90]]),
  ('handles_in',[[10,15,-30,-40,50,60],[60,15],[60,90],[10,90]]),
]
print('%-13s %-22s %-8s %-7s %-7s %s'%('case','carrier_bbox','covers','read_n','maxerr','verdict'))
for label,pts in cases:
    d=PSDImage.new('RGB',DOC)
    d.create_pixel_layer(Image.new('RGBA',(100,150),'white'),name='left',left=20,top=30)
    r=io.BytesIO();d.save(r);data=r.getvalue()
    with TemporaryDirectory() as td:
        p=Path(td)/'s.psd';p.write_bytes(data)
        try: ob=annotate_psd(p,[{'name':'left','sourceLayerIndex':0,'paths':[pts]}],WORK,[0])
        except Exception as ex:
            print('%-13s EXC %s: %s'%(label,type(ex).__name__,ex));continue
    o=PSDImage.open(io.BytesIO(ob))
    car=next((l for l in o.descendants() if l.has_vector_mask()),None)
    if car is None: print('%-13s NO CARRIER'%label);continue
    rd=layer_paths(car,o.size); b=car.bbox
    allp=[]
    for n in pts:
        for i in range(0,len(n)-1,2): allp.append((n[i]*SX,n[i+1]*SY))
    xs=[q[0] for q in allp];ys=[q[1] for q in allp]
    covers = b[0]<=min(xs) and b[1]<=min(ys) and b[2]>=max(xs) and b[3]>=max(ys)
    if not rd:
        print('%-13s %-22s %-8s %-7s %-7s %s'%(label,b,covers,0,'-','EMPTY READBACK'));continue
    act=np.asarray(rd[0],float)
    exp=np.array([[n[0]*SX,n[1]*SY] for n in pts])
    err=float(np.linalg.norm(act[:,:2]-exp,axis=1).max()) if act.shape[0]==exp.shape[0] else float('nan')
    verdict='OK' if err<=1.0 else 'PATH ALTERED'
    print('%-13s %-22s %-8s %-7d %-7.3f %s'%(label,b,covers,len(rd),err,verdict))
