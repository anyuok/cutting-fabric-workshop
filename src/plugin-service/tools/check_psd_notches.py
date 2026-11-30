"""Compare closed-gap notch connectivity before/after tracing on the same PSD."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from PIL import Image,ImageDraw
from psd_tools import PSDImage
from app.curve_fit import prepare_pattern_alpha
from tools.check_psd_auto import sample


def raster(region,size,bbox,work_size,original_size):
    sx=work_size[0]/original_size[0];sy=work_size[1]/original_size[1]
    paths=[c/[sx,sy]-bbox[:2] for c in sample(region['paths'])]
    mask=np.zeros((size[1],size[0]),np.uint8)
    cv2.fillPoly(mask,[np.rint(c).astype('int32') for c in paths],255)
    labels=cv2.connectedComponents(np.pad((mask==0).astype('uint8'),1,constant_values=1),connectivity=8)[1]
    return paths,labels


def main():
    source,output=map(Path,sys.argv[1:]);after=json.loads((output/'import.json').read_text(encoding='utf-8'));before=json.loads((output/'before-paths.json').read_text(encoding='utf-8'))
    psd=PSDImage.open(source);layers=list(psd.descendants());old={r['layer_index']:r for r in before['regions']};cases=[];panels=[]
    for region in after['regions']:
        if not region.get('notch_count'):continue
        layer=layers[region['layer_index']];rgba=np.array(layer.topil().convert('RGBA'));alpha=rgba[:,:,3]
        repaired,count=prepare_pattern_alpha(alpha,rgba[:,:,:3]);changed=(alpha>127)&(repaired==0)
        new_curves,new_labels=raster(region,layer.size,np.array(layer.bbox),[after['width'],after['height']],after['original_size'])
        old_curves,old_labels=raster(old[region['layer_index']],layer.size,np.array(layer.bbox),[before['width'],before['height']],before['original_size'])
        cs,hierarchy=cv2.findContours((alpha>127).astype('uint8'),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        for i,c in enumerate(cs):
            if hierarchy[0,i,3]<0:continue
            x,y,w,h=cv2.boundingRect(c)
            if cv2.contourArea(c)<12 or min(w,h)<3 or max(w,h)>100:continue
            x0,y0=max(0,x-4),max(0,y-4);x1,y1=min(alpha.shape[1],x+w+4),min(alpha.shape[0],y+h+4)
            if not changed[y0:y1,x0:x1].any():continue
            center=np.rint(c[:,0,:].mean(axis=0)).astype(int);cx,cy=center
            case={'layer':layer.name,'layer_index':region['layer_index'],'bbox':[x,y,w,h],'before_open':bool(old_labels[cy+1,cx+1]==old_labels[0,0]),'after_open':bool(new_labels[cy+1,cx+1]==new_labels[0,0])}
            cases.append(case)
            if region['layer_index'] not in (10,11):continue
            left=max(0,x-25);top=max(0,y-25);right=min(alpha.shape[1],x+w+25);bottom=min(alpha.shape[0],y+h+25)
            image=Image.fromarray(rgba).crop((left,top,right,bottom));yy,xx=np.indices((image.height,image.width));checker=np.where(((xx//4+yy//4)%2)[...,None],220,245).astype('uint8');checker=np.repeat(checker,3,axis=2)
            base=Image.fromarray(checker).convert('RGBA');base.alpha_composite(image)
            pair=Image.new('RGB',(800,320),'white')
            for column,(curves,color,label) in enumerate([(old_curves,'#d54333','BEFORE'),(new_curves,'#137a4e','AFTER')]):
                tile=base.convert('RGB').resize((400,280),Image.Resampling.NEAREST);draw=ImageDraw.Draw(tile)
                for curve in curves:
                    points=[((p[0]-left)*400/(right-left),(p[1]-top)*280/(bottom-top)) for p in curve]
                    draw.line(points+[points[0]],fill=color,width=2)
                pair.paste(tile,(column*400,40));ImageDraw.Draw(pair).text((column*400+10,10),label+' '+str(region['layer_index'])+' '+str((x,y)),fill=color)
            panels.append(pair)
    assert len(cases)==after['notch_count'],(len(cases),after['notch_count'])
    assert all(c['after_open'] for c in cases),cases
    result={'cases':cases,'total':len(cases),'before_open':sum(c['before_open'] for c in cases),'after_open':sum(c['after_open'] for c in cases)}
    (output/'notch-connectivity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    gallery=Image.new('RGB',(800,320*len(panels)),'white')
    for i,panel in enumerate(panels):gallery.paste(panel,(0,320*i))
    gallery.save(output/'notch-closeups-before-after.png')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
