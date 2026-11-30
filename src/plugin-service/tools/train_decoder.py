"""Small CPU mask-decoder fine-tune; called only by a local training job."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/sam2'))
import cv2,numpy as np,torch
from PIL import Image
from app.training_prompts import make_prompt
from app.training_loss import decoder_loss
from app.candidate_gate import assess_candidate
from app.evaluation import mask_metrics
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def run(config_path):
    torch.set_num_threads(4);torch.manual_seed(42)
    config=json.loads(Path(config_path).read_text(encoding='utf-8'));folder=Path(config_path).parent
    def state(**data):
        p=folder/'state.tmp';p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');p.replace(folder/'state.json')
    try:
        state(status='running',stage='加载基础模型',step=0)
        model=build_sam2('configs/sam2/sam2_hiera_t.yaml',str(ROOT/'training_runtime/checkpoints/sam2_hiera_tiny.pt'),device='cpu',apply_postprocessing=False)
        for parameter in model.parameters():parameter.requires_grad_(False)
        for parameter in model.sam_mask_decoder.parameters():parameter.requires_grad_(True)
        predictor=SAM2ImagePredictor(model);optimizer=torch.optim.AdamW(model.sam_mask_decoder.parameters(),lr=1e-5)
        cached_key=None;features=None
        def forward(row,mode="point",seed=0,with_negative=False):
            nonlocal cached_key,features
            image=np.array(Image.open(row['image']).convert('RGB'));mask=np.array(Image.open(row['mask']).convert('L'))>127
            if not np.any(mask):raise ValueError('训练蒙版为空')
            if row['image']!=cached_key:
                predictor.set_image(image);features={'image_embed':predictor._features['image_embed'].clone(),'high_res_feats':[x.clone() for x in predictor._features['high_res_feats']]};cached_key=row['image']
            points,labels=make_prompt(mask,mode,seed,with_negative=with_negative)
            points=points*np.array([1024/image.shape[1],1024/image.shape[0]],np.float32)
            coords=torch.from_numpy(points)[None]
            with torch.no_grad():sparse,dense=model.sam_prompt_encoder(points=(coords,torch.from_numpy(labels)[None]),boxes=None,masks=None)
            logits,quality,_,_=model.sam_mask_decoder(image_embeddings=features['image_embed'],image_pe=model.sam_prompt_encoder.get_dense_pe(),sparse_prompt_embeddings=sparse,dense_prompt_embeddings=dense,multimask_output=False,repeat_image=False,high_res_features=features['high_res_feats'])
            target=torch.from_numpy(cv2.resize(mask.astype(np.float32),(logits.shape[-1],logits.shape[-2]),interpolation=cv2.INTER_NEAREST))[None,None]
            return logits[:,:1],target,quality[:,:1]
        def evaluate():
            scores={mode:[] for mode in ('point','stroke','box')};rows=[];model.sam_mask_decoder.eval()
            with torch.no_grad():
                for sample,row in enumerate(config['validation']):
                    for mode in scores:
                        logits,target,_=forward(row,mode);a=logits>0;b=target>.5
                        metrics=mask_metrics(a[0,0].numpy().astype(np.uint8)*255,b[0,0].numpy().astype(np.uint8)*255)
                        scores[mode].append(metrics['iou']);rows.append({'sample':sample,'part':row.get('part',str(sample)),'prompt':mode,**metrics})
            return ({mode:float(np.mean(values)) for mode,values in scores.items()} if config['validation'] else {}),rows
        baseline_modes,baseline_cases=evaluate();baseline=float(np.mean(list(baseline_modes.values()))) if baseline_modes else None;losses=[];total=len(config['train'])*config['epochs']*3;step=0
        for epoch in range(config['epochs']):
            model.sam_mask_decoder.train()
            for sample,row in enumerate(config['train']):
                for mode in ('point','stroke','box'):
                    logits,target,quality=forward(row,mode,epoch*1000+step,with_negative=bool((epoch+sample)%2));loss,score_loss=decoder_loss(logits,target,quality)
                    optimizer.zero_grad();loss.backward();optimizer.step();step+=1;losses.append(float(loss.detach()))
                    state(status='running',stage='微调裁片蒙版、边界与候选质量评分',step=step,total=total,epoch=epoch+1,loss=losses[-1],quality_loss=float(score_loss.detach()),baseline_iou=baseline)
        candidate_modes,candidate_cases=evaluate();candidate=float(np.mean(list(candidate_modes.values()))) if candidate_modes else None;tmp=folder/'candidate.tmp';torch.save({'model':model.state_dict()},tmp);tmp.replace(folder/'candidate.pt')
        gate=assess_candidate(baseline_cases,candidate_cases)
        (folder/'validation_report.json').write_text(json.dumps({'baseline':baseline_cases,'candidate':candidate_cases,'gate':gate},ensure_ascii=False,indent=2),encoding='utf-8')
        state(status='completed',stage='已生成候选，未自动启用',step=step,total=total,losses=losses,baseline_iou=baseline,candidate_iou=candidate,baseline_by_prompt=baseline_modes,candidate_by_prompt=candidate_modes,gate=gate,eligible=gate['eligible'] and not config.get('smoke'),smoke=config.get('smoke',False),note='训练含真实部位蒙版边界损失；验证为无负点的点选、划线及框选提示下256像素蒙版IoU与2像素容差边界F1；保护逐部位边界，不代表新图一键裁片准确率')
    except Exception as e:
        state(status='failed',stage='训练失败',error=str(e));raise
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config');run(p.parse_args().config)
