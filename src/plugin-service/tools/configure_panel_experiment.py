"""Derive visible-panel labels and a source-disjoint offline experiment config."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw
from psd_tools import PSDImage
from psd_tools.composite.vector import draw_vector_mask
from app.panel_annotations import visible_panels

def configure(folder,review_file=None):
    folder=Path(folder).resolve();materials=json.loads((folder/'materials.json').read_text(encoding='utf-8'))
    target=folder/'visible-masks';target.mkdir(exist_ok=True)
    excluded=json.loads(Path(review_file).read_text(encoding='utf-8')) if review_file else {}
    all_ids={r['id'] for m in materials for r in m['parts']}
    if not isinstance(excluded,dict) or any(k not in all_ids or not isinstance(v,str) for k,v in excluded.items()):raise ValueError('检查记录包含未知部位或无效原因')
    config={'epochs':6,'granularity':.35,'learning_rate':1e-5,'train':[],'validation':[],'test':[],'model':'UnSAMv2+ panel experiment'};review=[]
    for material in materials:
        if not material['parts']:continue
        psd=PSDImage.open(material['file']);priority={}
        for index,layer in enumerate(psd.descendants()):
            if not layer.vector_mask or layer.vector_mask.disabled:continue
            raster=(np.clip(np.squeeze(draw_vector_mask(layer,viewport=(0,0,*psd.size))),0,1)*255).astype(np.uint8)
            priority[hashlib.sha256((raster>127).tobytes()).hexdigest()]=index
        rows=material['parts'];raw=[np.array(Image.open(row['mask']).convert('L')) for row in rows]
        ordered=sorted(zip(rows,raw),key=lambda pair:priority[hashlib.sha256((pair[1]>127).tobytes()).hexdigest()])
        visible=visible_panels([mask for _,mask in ordered]);source=ordered[0][0]['image']
        sheet=Image.new('RGB',(1000,((len(ordered)+3)//4)*280),'white')
        for i,((row,raw),mask) in enumerate(zip(ordered,visible)):
            visible_area=int(np.count_nonzero(mask));reason=None
            if visible_area<16:reason='被上方裁片遮挡或可见区域不足16像素'
            reason=excluded.get(row['id'],reason)
            path=target/(row['id']+'.png');Image.fromarray(mask).save(path)
            group='train' if material['style'] in ('款式1','款式2','款式3') else 'validation' if material['style']=='款式4' else 'test'
            record={**row,'image':source,'mask':str(path),'raw_mask':row['mask'],'style':material['style'],'visible_area':visible_area}
            review.append({**record,'split':group,'excluded_reason':reason})
            if not reason:config[group].append(record)
            rgb=np.array(Image.open(source).convert('RGB'));on=mask>127;rgb[on]=(rgb[on]*.5+np.array([100,100,255])*.5).astype(np.uint8)
            thumb=Image.fromarray(rgb).resize((250,250));x,y=i%4*250,i//4*280;sheet.paste(thumb,(x,y));ImageDraw.Draw(sheet).text((x+5,y+252),f"{i+1} area={visible_area}"+(' EXCLUDED' if reason else ''),fill='black')
        sheet.save(folder/(material['style']+'-visible.jpg'))
    sources=[{r['source_hash'] for r in config[group]} for group in ('train','validation','test')]
    if any(not s for s in sources) or any(sources[i]&sources[j] for i in range(3) for j in range(i)):raise ValueError('原图分组为空或发生泄漏')
    (folder/'review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
    experiment=folder/'experiment';experiment.mkdir(exist_ok=True)
    (experiment/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({group:len(config[group]) for group in ('train','validation','test')}))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder');parser.add_argument('--review');args=parser.parse_args();configure(args.folder,args.review)
