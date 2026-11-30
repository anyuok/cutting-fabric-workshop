import hashlib,io,json,threading,uuid,zipfile
from datetime import datetime,timezone
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

def mask_prompt(mask):
    if mask is None or not np.any(mask):return np.zeros((1,1,256,256),np.float32),np.zeros(1,np.float32)
    probability=cv2.resize(mask.astype(np.float32)/255,(256,256),interpolation=cv2.INTER_AREA)
    probability=np.clip(probability,.05,.95)
    return np.log(probability/(1-probability))[None,None].astype(np.float32),np.ones(1,np.float32)

def apply_corrections(mask,correction):
    if correction is None:return mask
    if correction.shape!=(*mask.shape,4):raise ValueError('修正蒙版尺寸错误')
    out=mask.copy();locked=correction[:,:,3]>0;out[locked]=correction[:,:,0][locked]
    return out

class SampleStore:
    def __init__(self,root):self.root=Path(root);self.lock=threading.Lock()
    def save(self,image,mask,meta,confirmed=False):
        if mask.shape!=image.shape[:2] or not np.any(mask):raise ValueError('样本蒙版为空或尺寸错误')
        source=hashlib.sha256(image.tobytes()).hexdigest();ident=uuid.uuid4().hex
        record={'id':ident,'source_hash':source,'split':'validation' if int(source[:8],16)%5==0 else 'train','status':'confirmed' if confirmed else 'pending','created_at':datetime.now(timezone.utc).isoformat(),'width':image.shape[1],'height':image.shape[0],'part':str(meta.get('part',''))[:100],'name':str(meta.get('name',''))[:100],'model':'sam2_hiera_tiny','prompts':meta.get('prompts',{}),'paths':meta.get('paths',[]),'correction_events':meta.get('events',[]),'correction_pixels':int(meta.get('correction_pixels',0))}
        with self.lock:
            for p in self.root.glob('*/record.json'):
                prior=json.loads(p.read_text(encoding='utf-8'))
                if prior['source_hash']==source:record['split']=prior['split'];break
            folder=self.root/ident;folder.mkdir(parents=True)
            Image.fromarray(image).save(folder/'image.png');Image.fromarray(mask).save(folder/'mask.png')
            (folder/'record.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        return record
    def list(self):
        if not self.root.exists():return []
        records=[json.loads(p.read_text(encoding='utf-8')) for p in self.root.glob('*/record.json')]
        return sorted([r for r in records if r.get('status')!='deleted'],key=lambda r:r['created_at'],reverse=True)
    def delete(self,ident,restore=False):
        if not isinstance(ident,str) or not __import__('re').fullmatch('[0-9a-f]{32}',ident):raise ValueError('样本编号错误')
        with self.lock:
            p=self.root/ident/'record.json';d=json.loads(p.read_text(encoding='utf-8'))
            if restore:d['status']=d.get('previous_status','pending')
            elif d['status']!='deleted':d['previous_status']=d['status'];d['status']='deleted'
            p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        return d
    def review(self,ident,confirmed):
        if len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):raise ValueError('样本编号错误')
        with self.lock:
            p=self.root/ident/'record.json';d=json.loads(p.read_text(encoding='utf-8'));d['status']='confirmed' if confirmed else 'pending';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        return d
    def confirmed(self):return [r for r in self.list() if r['status']=='confirmed']
    def edit(self,ident,name,part,split):
        if not __import__('re').fullmatch('[0-9a-f]{32}',ident) or split not in ['train','validation']:raise ValueError('样本或集合错误')
        name=str(name).strip();part=str(part).strip()
        if not name or not part or max(len(name),len(part))>100:raise ValueError('请填写100字以内的名称和真实部位')
        with self.lock:
            path=self.root/ident/'record.json';record=json.loads(path.read_text(encoding='utf-8'));record.update(name=name,part=part)
            for p in self.root.glob('*/record.json'):
                r=record if p==path else json.loads(p.read_text(encoding='utf-8'))
                if r['source_hash']==record['source_hash']:
                    r['split']=split;p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
        return record
    def export(self):
        out=io.BytesIO();rows=self.confirmed()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for r in rows:
                for name in ['image.png','mask.png','record.json']:z.write(self.root/r['id']/name,f"{r['split']}/{r['id']}/{name}")
            z.writestr('manifest.json',json.dumps(rows,ensure_ascii=False,indent=2))
            z.writestr('README.txt','仅含人工确认样本；相同原图按 source_hash 分在同一集合，避免同图裁片跨训练/验证集。\n这是训练素材包，不是已训练模型。需转换为官方 SAM2 数据格式并单独运行微调。\n推荐用独立款式作最终测试集，按部位评估 IoU、边界质量和修正时间；验证优于旧模型才部署，保留旧模型。')
        return out.getvalue()
