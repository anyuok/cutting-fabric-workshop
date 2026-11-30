"""Prepare a user-selected material folder for isolated panel-training experiments."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import cv2,numpy as np
from PIL import Image,ImageDraw
from app.learning import SampleStore
from app.psd_samples import import_psd_samples

def prepare(source,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    store=SampleStore(output/'samples');manifest=output/'materials.json'
    old=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else []
    known={r['file']:r for r in old};report=[]
    for psd in sorted(Path(source).rglob('*.psd')):
        key=str(psd.resolve())
        if key in known:report.append(known[key]);continue
        before={r['id'] for r in store.list()}
        try:
            with psd.open('rb') as stream:counts=import_psd_samples(stream,store)
            rows=[r for r in store.list() if r['id'] not in before]
            entry={'file':key,'style':psd.parent.name,'counts':counts,'parts':[]}
            sheet=Image.new('RGB',(1000,max(1,(len(rows)+3)//4)*280),'white')
            masks=[]
            for i,r in enumerate(rows):
                image_path=store.root/r['id']/'image.png';mask_path=store.root/r['id']/'mask.png'
                rgb=np.array(Image.open(image_path).convert('RGB'));mask=np.array(Image.open(mask_path).convert('L'))>127
                colored=rgb.copy();colored[mask]=(colored[mask]*.5+np.array([120,110,255])*.5).astype(np.uint8)
                edges=cv2.morphologyEx(mask.astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0;colored[edges]=[0,190,100]
                thumb=Image.fromarray(colored).resize((250,250));x,y=i%4*250,i//4*280;sheet.paste(thumb,(x,y));ImageDraw.Draw(sheet).text((x+5,y+252),f"{i+1}: {r['id'][:8]} area={int(mask.sum())}",fill='black')
                entry['parts'].append({'id':r['id'],'part':r['part'],'image':str(image_path),'mask':str(mask_path),'source_hash':r['source_hash'],'area':int(mask.sum())});masks.append(mask)
            overlaps=[]
            for i,a in enumerate(masks):
                for j in range(i):
                    overlap=int(np.count_nonzero(a&masks[j]));fraction=overlap/max(1,min(int(a.sum()),int(masks[j].sum())))
                    if fraction>.1:overlaps.append({'parts':[j+1,i+1],'fraction_of_smaller':fraction})
            entry['overlaps']=overlaps
            if rows:sheet.save(output/f"annotations-{len(report)+1}.jpg")
        except ValueError as error:entry={'file':key,'style':psd.parent.name,'error':str(error),'parts':[]}
        report.append(entry);print(json.dumps({'style':entry['style'],'parts':len(entry['parts']),'overlaps':len(entry.get('overlaps',[])),'error':entry.get('error')},ensure_ascii=True),flush=True)
    manifest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('output');args=parser.parse_args();prepare(args.source,args.output)
