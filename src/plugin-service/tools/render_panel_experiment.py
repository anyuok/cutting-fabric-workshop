"""Render every fixed-seed test prediction against held-out panel annotations."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from PIL import Image,ImageDraw
from app.training_prompts import make_prompt

def render(folder):
    folder=Path(folder);config=json.loads((folder/'config.json').read_text(encoding='utf-8'));report=json.loads((folder/'report.json').read_text(encoding='utf-8'))
    for group in ('validation','test'):
        original={r['sample']:r for r in report[group]['baseline'] if r['prompt']=='point-0'}
        candidate={r['sample']:r for r in report[group]['candidate'] if r['prompt']=='point-0'}
        for start in range(0,len(config[group]),4):
            count=min(4,len(config[group])-start);sheet=Image.new('RGB',(1200,50+count*350),'white');draw=ImageDraw.Draw(sheet)
            for col,label in enumerate(('Reviewed visible-panel target','UnSAMv2+ base, one click','Fine-tuned model, one click')):draw.text((col*400+10,15),label,fill='black')
            for line,index in enumerate(range(start,start+count)):
                row=config[group][index];image=np.array(Image.open(row['image']).convert('RGB'));target=np.array(Image.open(row['mask']).convert('L'))>127
                point=make_prompt(target,'point',0)[0][0]
                masks=[target,np.array(Image.open(original[index]['prediction']))>127,np.array(Image.open(candidate[index]['prediction']))>127]
                combined=np.logical_or.reduce(masks);ys,xs=np.where(combined);box=(max(0,int(xs.min())-15),max(0,int(ys.min())-15),min(image.shape[1],int(xs.max())+16),min(image.shape[0],int(ys.max())+16))
                for col,mask in enumerate(masks):
                    view=image.copy();view[mask]=(view[mask]*.55+np.array([145,100,240])*.45).astype(np.uint8)
                    edge=cv2.morphologyEx(target.astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0;view[edge]=[0,190,70]
                    thumb=Image.fromarray(view).crop(box);thumb.thumbnail((390,310))
                    px=(point[0]-box[0])*thumb.width/(box[2]-box[0]);py=(point[1]-box[1])*thumb.height/(box[3]-box[1]);ImageDraw.Draw(thumb).ellipse((px-4,py-4,px+4,py+4),fill='red',outline='white',width=1)
                    x=col*400+(400-thumb.width)//2;y=50+line*350;sheet.paste(thumb,(x,y))
                    metrics='' if col==0 else f" IoU={(original if col==1 else candidate)[index]['iou']:.3f} F1={(original if col==1 else candidate)[index]['boundary_f1_2px']:.3f}"
                    draw.text((col*400+10,y+315),f"part {index+1}"+metrics,fill='black')
            sheet.save(folder/f'{group}-compare-{start//4+1}.jpg')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder');args=parser.parse_args();render(args.folder)
