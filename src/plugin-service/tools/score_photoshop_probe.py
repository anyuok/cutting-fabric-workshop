"""Score real Photoshop RGB-only clicks against locally retained annotations."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import cv2,numpy as np
from PIL import Image,ImageDraw
from app.evaluation import mask_metrics

def main():
    folder=ROOT/'reference/paid-local-ps';rows=json.loads((ROOT/'reference/panel-materials/dataset/review.json').read_text(encoding='utf-8'))
    cases=[('back','款式2',[500,470]),('front','款式1',[485,210]),('lapel','款式3',[438,249])]
    sheet=Image.new('RGB',(1200,3*430),'white');draw=ImageDraw.Draw(sheet);report=[]
    for row_index,(name,style,point) in enumerate(cases):
        matches=[]
        for r in rows:
            if r['style']!=style or r['excluded_reason']:continue
            mask=np.array(Image.open(r['mask']).convert('L'))>127
            if mask[point[1],point[0]]:matches.append((r,mask))
        if len(matches)!=1:raise ValueError(f'{name}: expected one visible target at the intended click, got {len(matches)}')
        record,target=matches[0];rgb=np.array(Image.open(record['image']).convert('RGB'))
        path=folder/f'PSOfflineTrial-{name}-selection.png';prediction=np.array(Image.open(path).convert('L'))>127
        if prediction.shape!=target.shape or not prediction.any():raise ValueError('导出选区为空或尺寸不一致')
        metrics=mask_metrics(prediction.astype(np.uint8)*255,target.astype(np.uint8)*255)
        report.append({'case':name,'style':style,'point':point,'target_part':record['part'],'target_area':int(target.sum()),'selection_area':int(prediction.sum()),'prediction':str(path),**metrics})
        for column,on in enumerate([np.zeros_like(target),target,prediction]):
            view=rgb.copy();view[on]=(view[on]*.55+np.array([120,100,250])*.45).astype(np.uint8)
            if column:
                edge=cv2.morphologyEx(target.astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0;view[edge]=[0,190,70]
            thumb=Image.fromarray(view).resize((400,400));px,py=point[0]*.4,point[1]*.4;ImageDraw.Draw(thumb).ellipse((px-4,py-4,px+4,py+4),fill='red',outline='white')
            x,y=column*400,row_index*430;sheet.paste(thumb,(x,y));label=['RGB + one click','Target panel','Photoshop object selection'][column]
            if column==2:label+=f" IoU={metrics['iou']:.3f}"
            draw.text((x+5,y+405),name+' | '+label,fill='black')
    sheet.save(folder/'comparison.jpg')
    (folder/'report.json').write_text(json.dumps({'version':'Photoshop 27.1.0','tool':'Object Selection, default mode, single internal click','cases':report,'note':'Only RGB test copies opened. No PSD mask or stored selection entered inference. Original PSD annotations used only after export to calculate metrics. Object Selection documented as on-device; no cloud processing command or image upload was invoked. Three controlled cases do not establish all Photoshop selection modes or all images.'},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=True))

if __name__=='__main__':main()
