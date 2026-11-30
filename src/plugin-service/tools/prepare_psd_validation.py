"""Extract a user-specified PSD into an offline validation folder, never the sample library."""
import argparse,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.composite.vector import draw_vector_mask

def main():
    parser=argparse.ArgumentParser();parser.add_argument('psd');parser.add_argument('output');args=parser.parse_args()
    output=Path(args.output).resolve();output.mkdir(parents=True,exist_ok=True)
    psd=PSDImage.open(args.psd);w,h=psd.size
    source=next((l for l in psd.descendants() if l.name.lower() in ('bg','原图','底图','背景') and not l.is_group() and l.bbox==(0,0,w,h)),None)
    if source is None:raise ValueError('未找到全幅原图层，请先检查 PSD，不能用未知合成图代替原图')
    image=source.topil().convert('RGB');image.save(output/'image.png')
    source_hash=hashlib.sha256(np.array(image).tobytes()).hexdigest();rows=[]
    for layer in psd.descendants():
        if not layer.is_group() or not layer.vector_mask:continue
        coverage=np.squeeze(draw_vector_mask(layer,viewport=(0,0,w,h)))
        mask=(np.clip(coverage,0,1)*255).astype(np.uint8)
        if mask.shape!=(h,w) or not np.any(mask>127):continue
        name=f'mask-{len(rows)+1:03d}.png';Image.fromarray(mask).save(output/name)
        rows.append({'image':str(output/'image.png'),'mask':str(output/name),'part':layer.name,'source_hash':source_hash})
    if not rows:raise ValueError('PSD 未找到可用人工矢量部位')
    manifest={'source_psd':str(Path(args.psd).resolve()),'source_hash':source_hash,'validation':rows,'note':'仅用于离线独立验证，未加入用户样本库或运行时预置数据'}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'parts':len(rows),'source_hash':source_hash}))

if __name__=='__main__':main()
