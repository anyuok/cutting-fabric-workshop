"""Read PSD layer structures without importing anything into the user library."""
import argparse,json
from pathlib import Path
from psd_tools import PSDImage

def main():
    parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('output');args=parser.parse_args()
    output=Path(args.output);output.mkdir(parents=True,exist_ok=True);rows=[]
    for path in sorted(Path(args.source).rglob('*.psd')):
        psd=PSDImage.open(path);layers=[]
        for layer in psd.descendants():
            if layer.vector_mask or layer.mask or (not layer.is_group() and layer.size==psd.size):
                ancestors=[];parent=layer.parent
                while parent and parent is not psd:ancestors.append(parent.name);parent=parent.parent
                layers.append({'name':layer.name,'parents':ancestors,'group':layer.is_group(),'visible':layer.visible,'bbox':layer.bbox,'vector':bool(layer.vector_mask),'vector_disabled':layer.vector_mask.disabled if layer.vector_mask else None,'raster':bool(layer.mask)})
        rows.append({'file':str(path),'size':psd.size,'layers':layers})
        print(json.dumps({'file':path.parent.name+'/'+path.name,'size':psd.size,'layers':len(layers),'full_images':[l['name'] for l in layers if not l['group'] and l['bbox']==(0,0,*psd.size)]},ensure_ascii=True),flush=True)
    (output/'inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
