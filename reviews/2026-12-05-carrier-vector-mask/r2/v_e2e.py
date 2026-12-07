import io,sys,gc,time,tracemalloc
sys.path.insert(0,'.')
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pathlib import Path
from tempfile import TemporaryDirectory
from app.psd_export import annotate_psd,read_piece_paths,_carrier_bounds
from app.reference import layer_paths

print('=== E2E 6299x6906, 5 pieces from one layer ===')
W,H=6299,6906
d=PSDImage.new('RGB',(W,H))
d.create_pixel_layer(Image.new('RGBA',(3000,3000),'white'),name='panel',left=10,top=10)
r=io.BytesIO();d.save(r);data=r.getvalue()
names=['body-1','body-2','strip-1','strip-2','strip-3']
pieces=[{'name':n,'sourceLayerIndex':0,'paths':[[[100+i*40,100],[600+i*40,100],[600+i*40,600],[100+i*40,600]]]} for i,n in enumerate(names)]
with TemporaryDirectory() as td:
    p=Path(td)/'s.psd';p.write_bytes(data)
    gc.collect();tracemalloc.start();t0=time.time()
    ob=annotate_psd(p,pieces,(W,H),[0])
    peak=tracemalloc.get_traced_memory()[1]/1e6;el=time.time()-t0;tracemalloc.stop()
print('export ok bytes=%d (source %d, growth %+d) peak=%.0fMB time=%.2fs'%(len(ob),len(data),len(ob)-len(data),peak,el))
o=PSDImage.open(io.BytesIO(ob))
for pc in pieces:
    rd=read_piece_paths(o,pc['name'],source_layer_index=0)
    a=np.asarray(rd[0],float)[:,:2];e=np.asarray(pc['paths'][0],float)[:,:2]
    print('  %-8s readback=%d maxerr=%.4f'%(pc['name'],len(rd),float(np.linalg.norm(a-e,axis=1).max())))

print()
print('=== carrier path fidelity when bounds are CLAMPED (path partly/fully outside canvas) ===')
for label,pts in [
  ('negative',[[-50,-40],[60,15],[60,90],[10,90]]),
  ('beyond',[[10,15],[600,15],[600,900],[10,900]]),
  ('way_beyond',[[10000,10000],[20000,10000],[20000,20000],[10000,20000]]),
  ('handles_out',[[10,15,-900,-900,900,900],[60,15],[60,90],[10,90]]),
]:
    dd=PSDImage.new('RGB',(600,800))
    dd.create_pixel_layer(Image.new('RGBA',(100,150),'white'),name='left',left=20,top=30)
    rr=io.BytesIO();dd.save(rr);ddata=rr.getvalue()
    with TemporaryDirectory() as td:
        p=Path(td)/'s.psd';p.write_bytes(ddata)
        try:
            ob=annotate_psd(p,[{'name':'left','sourceLayerIndex':0,'paths':[pts]}],(300,400),[0])
        except Exception as ex:
            print('  %-12s EXC %s: %s'%(label,type(ex).__name__,ex));continue
    oo=PSDImage.open(io.BytesIO(ob))
    car=next((l for l in oo.descendants() if l.has_vector_mask()),None)
    if car is None: print('  %-12s NO CARRIER'%label);continue
    rd=layer_paths(car,oo.size)
    exp=np.asarray(pts,float)[:,:2]
    act=np.asarray(rd[0],float)[:,:2] if rd else np.zeros((0,2))
    b=car.bbox
    # does carrier bbox cover all anchors AND handles?
    allpts=[]
    for n in pts:
        for i in range(0,len(n)-1,2): allpts.append((n[i]*2,n[i+1]*2))
    xs=[q[0] for q in allpts];ys=[q[1] for q in allpts]
    covered = b[0]<=min(xs) and b[1]<=min(ys) and b[2]>=max(xs) and b[3]>=max(ys)
    err=float(np.linalg.norm(act-exp,axis=1).max()) if act.shape==exp.shape else -1
    print('  %-12s bbox=%s covers_all_anchors_and_handles=%s readback_n=%d maxerr=%.4f'%(label,b,covered,len(rd),err))
