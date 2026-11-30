"""Offline visible-panel fine-tune. Never activates a model or replays PSD masks."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'training_runtime/unsamv2/sam2'))
import cv2,numpy as np,torch
from PIL import Image,ImageDraw
from app.training_prompts import make_prompt
from app.training_loss import decoder_loss
from app.evaluation import mask_metrics
from app.panel_quality import panel_quality_gate
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

def run(config_path):
    folder=Path(config_path).resolve().parent;config=json.loads(Path(config_path).read_text(encoding='utf-8'))
    torch.set_num_threads(4);torch.manual_seed(42);started=time.monotonic()
    def state(**data):
        temp=folder/'state.tmp';temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(folder/'state.json')
    try:
        images={};masks={};groups=[]
        for group in ('train','validation','test'):
            hashes=set()
            for row in config[group]:
                key=row['image']
                if key not in images:images[key]=np.array(Image.open(key).convert('RGB'))
                hashes.add(hashlib.sha256(images[key].tobytes()).hexdigest())
                masks[row['mask']]=np.array(Image.open(row['mask']).convert('L'))>127
                if masks[row['mask']].shape!=images[key].shape[:2] or not masks[row['mask']].any():raise ValueError('部位蒙版为空或与原图不一致')
            groups.append(hashes)
        if any(not s for s in groups) or any(groups[i]&groups[j] for i in range(3) for j in range(i)):raise ValueError('训练、验证、测试原图为空或存在重合')
        epochs=int(config['epochs']);level=float(config['granularity'])
        if not 1<=epochs<=20 or not 0<=level<=1:raise ValueError('训练参数超出范围')
        state(status='running',stage='加载本地部位分割基础模型',step=0,total=len(config['train'])*epochs)
        model=build_sam2('configs/unsamv2_small.yaml',str(ROOT/'models/unsamv2/unsamv2_plus_verified.pt'),device='cpu',apply_postprocessing=False)
        for p in model.parameters():p.requires_grad_(False)
        for name,p in model.sam_mask_decoder.named_parameters():
            # These projections run during image encoding and stay frozen with cached features.
            p.requires_grad_(not name.startswith(('conv_s0.','conv_s1.')))
        predictor=SAM2ImagePredictor(model);cache={};gra=torch.tensor([[level]],dtype=torch.float32)
        def forward(row,seed=0,negative=False):
            key=row['image'];image=images[key];mask=masks[row['mask']]
            if key not in cache:
                predictor.set_image(image);cache[key]={'image_embed':predictor._features['image_embed'].clone(),'high_res_feats':[x.clone() for x in predictor._features['high_res_feats']]}
            points,labels=make_prompt(mask,'point',seed,with_negative=negative)
            points*=np.array([1024/image.shape[1],1024/image.shape[0]],np.float32)
            with torch.no_grad():sparse,dense=model.sam_prompt_encoder(points=(torch.from_numpy(points)[None],torch.from_numpy(labels)[None]),boxes=None,masks=None,gra=gra)
            logits,quality,_,_=model.sam_mask_decoder(image_embeddings=cache[key]['image_embed'],image_pe=model.sam_prompt_encoder.get_dense_pe(),sparse_prompt_embeddings=sparse,dense_prompt_embeddings=dense,multimask_output=False,repeat_image=False,high_res_features=cache[key]['high_res_feats'])
            target=torch.from_numpy(cv2.resize(mask.astype(np.float32),(logits.shape[-1],logits.shape[-2]),interpolation=cv2.INTER_NEAREST))[None,None]
            return logits,target,quality
        def evaluate(group,label,save=False):
            records=[];model.sam_mask_decoder.eval();out=folder/'predictions'/label
            if save:out.mkdir(parents=True,exist_ok=True)
            with torch.no_grad():
                for i,row in enumerate(config[group]):
                    for seed in (0,17,41):
                        logits,_,quality=forward(row,seed)
                        prediction=(torch.nn.functional.interpolate(logits,size=masks[row['mask']].shape,mode='bilinear',align_corners=False)[0,0]>0).numpy().astype(np.uint8)*255
                        record={'sample':i,'prompt':f'point-{seed}','part':row['part'],'style':row['style'],'quality':float(quality[0,0]),**mask_metrics(prediction,masks[row['mask']].astype(np.uint8)*255)}
                        if save:
                            path=out/f'{i:03d}-{seed}.png';Image.fromarray(prediction).save(path);record['prediction']=str(path)
                        records.append(record)
            return records
        baseline=evaluate('validation','base-validation',True)
        optimizer=torch.optim.AdamW([p for p in model.sam_mask_decoder.parameters() if p.requires_grad],lr=float(config.get('learning_rate',1e-5)))
        best=-1;step=0;history=[];checkpoint=folder/'candidate.pt'
        for epoch in range(epochs):
            model.sam_mask_decoder.train();losses=[]
            for sample,row in enumerate(config['train']):
                logits,target,quality=forward(row,epoch*1000+sample,negative=(epoch+sample)%3==0)
                loss,_=decoder_loss(logits,target,quality)
                optimizer.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.sam_mask_decoder.parameters(),1.);optimizer.step();step+=1;losses.append(float(loss.detach()))
                if step%5==0:state(status='running',stage='学习单击裁片及真实边界',epoch=epoch+1,step=step,total=epochs*len(config['train']),loss=losses[-1])
            validation=evaluate('validation',f'epoch-{epoch+1}');score=float(np.mean([r['iou'] for r in validation]));entry={'epoch':epoch+1,'loss':float(np.mean(losses)),'validation_iou':score,'validation_boundary_f1_2px':float(np.mean([r['boundary_f1_2px'] for r in validation]))};history.append(entry)
            print(json.dumps(entry),flush=True)
            if score>best:
                best=score;temp=folder/'candidate.tmp';torch.save({'model':model.state_dict(),'panel_model':{'engine':'unsamv2','granularity':level,'selected_epoch':epoch+1}},temp);temp.replace(checkpoint)
        # Reload the actual saved checkpoint, not an in-memory final epoch.
        saved=torch.load(checkpoint,map_location='cpu',weights_only=True);model.load_state_dict(saved['model'],strict=True)
        candidate_validation=evaluate('validation','candidate-validation',True)
        candidate_test=evaluate('test','candidate-test',True)
        base=build_sam2('configs/unsamv2_small.yaml',str(ROOT/'models/unsamv2/unsamv2_plus_verified.pt'),device='cpu',apply_postprocessing=False)
        model.load_state_dict(base.state_dict(),strict=True);del base
        baseline_test=evaluate('test','base-test',True)
        validation_gate=panel_quality_gate(baseline,candidate_validation);test_gate=panel_quality_gate(baseline_test,candidate_test)
        report={'engine':'UnSAMv2+ visible-panel fine-tune','selected_epoch':saved['panel_model']['selected_epoch'],'history':history,'source_counts':dict(zip(('train','validation','test'),map(len,groups))),'validation':{'baseline':baseline,'candidate':candidate_validation,'gate':validation_gate},'test':{'baseline':baseline_test,'candidate':candidate_test,'gate':test_gate},'eligible':validation_gate['eligible'] and test_gate['eligible'],'seconds':time.monotonic()-started,'note':'普通RGB与单个内部正点；无答案框、负点、PSD路径、历史蒙版输入。原图尺寸指标，2像素容差。内部点来自人工目标；测试款式本轮不参与模型选择，但同批素材曾用于早期实验，不是全新外部盲测。'}
        (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        state(status='completed',stage='训练与独立款式测试完成，未启用候选',step=step,total=step,eligible=report['eligible'],selected_epoch=report['selected_epoch'],validation=validation_gate,test=test_gate,seconds=report['seconds'])
        print(json.dumps({'eligible':report['eligible'],'validation':validation_gate,'test':test_gate},ensure_ascii=True),flush=True)
    except Exception as error:
        state(status='failed',stage='部位模型实验失败',error=str(error));raise

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('config');args=parser.parse_args();run(args.config)
