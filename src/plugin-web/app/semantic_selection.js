/* Optional local model candidates: preview first, explicitly confirm, then edit normally. */
let semanticEnabled=false,semanticState=null,semanticVersion=0,semanticPending=false,semanticController=null;
let semanticLoadingTimer=null;
function semanticRequestId(){return[...crypto.getRandomValues(new Uint8Array(16))].map(n=>n.toString(16).padStart(2,'0')).join('')}
function semanticStopLoading(){clearInterval(semanticLoadingTimer);semanticLoadingTimer=null;if(semanticState)semanticState.loading=false}
function semanticAbortServer(state){if(state?.action==='candidate'&&state.model==='semantic-sam'&&state.requestId)fetch('/api/semantic/cancel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({request_id:state.requestId}),keepalive:true}).catch(()=>{})}
function semanticStartLoading(state){
 semanticStopLoading();state.loading=true;state.started=performance.now();state.phase='preparing';state.polling=false;
 const stages={preparing:'准备本地任务',loading_runtime:'首次准备运行环境',loading_model:'首次加载模型权重',encoding_image:'计算本图特征与候选',decoding_cached:'复用图片特征，生成候选',packing_result:'整理候选结果'};
 const update=()=>{if(state!==semanticState||!state.loading)return;$('semanticLoading').textContent=semanticModelName(state.model)+' · '+(stages[state.phase]||stages.preparing)+' · 已等待 '+((performance.now()-state.started)/1000).toFixed(1)+'秒。图片不会上传。'};
 const poll=async()=>{if(state!==semanticState||!state.loading||state.polling||state.model!=='semantic-sam')return;state.polling=true;try{const r=await fetch('/api/semantic/status/'+state.requestId);if(r.ok){const data=await r.json();if(state===semanticState&&state.loading&&data.active&&stages[data.stage])state.phase=data.stage}}catch{}finally{state.polling=false}};
 update();semanticLoadingTimer=setInterval(()=>{update();void poll()},500);
}
const semanticButton=document.createElement('button');semanticButton.id='semanticTool';semanticButton.textContent='候选选片';semanticButton.title='开启后，用保留／去除点击目标，预览不同范围并确认';semanticButton.setAttribute('aria-pressed','false');
document.querySelector('[data-tool=seamRemove]').after(semanticButton);
semanticButton.hidden=true;semanticButton.title='当前部署未包含模型';
const semanticModelLabel=document.createElement('label');semanticModelLabel.className='semanticModelLabel';semanticModelLabel.hidden=true;semanticModelLabel.innerHTML='选片模型 <select id="semanticModel" aria-label="选片模型"><option value="semantic-sam">Semantic-SAM</option><option value="partglee">PartGLEE</option></select>';$('selectionContext').prepend(semanticModelLabel);
function semanticModelName(model=$('semanticModel').value){return model==='partglee'?'PartGLEE':'Semantic-SAM'}
$('semanticModel').onchange=()=>{if(semanticDialog.open)semanticCancel();render();status('已切换到 '+semanticModelName()+'，用保留／去除在衣片内部点击，再确认候选')};
const semanticStyle=document.createElement('link');semanticStyle.rel='stylesheet';semanticStyle.href='/app/semantic_selection.css';document.head.append(semanticStyle);
const semanticDialog=document.createElement('dialog');semanticDialog.id='semanticDialog';semanticDialog.innerHTML='<div class="previewHead"><b id="semanticTitle">选择衣片范围</b><button id="semanticClose">取消 ×</button></div><p id="semanticLoading" role="status" aria-live="polite" aria-busy="false"></p><div id="semanticGrid"></div><div class="semanticActions"><span>先点击缩略图，再确认。小范围在前，模型评分不代表准确率。</span><button id="semanticConfirm" class="primary" disabled>确认保留</button></div>';
document.body.append(semanticDialog);
function semanticScope(){return JSON.stringify(recognitionRange)}
function semanticCurrent(state){return state&&state.source===image&&state.base===maskURL()&&state.scope===semanticScope()&&state.model===$('semanticModel').value&&state.foreground===foregroundURL()&&JSON.stringify([positive,negative])===state.hints}
function semanticSnapshot(extra={}){return{source:image,base:maskURL(),scope:semanticScope(),scopeMask:recognitionRange?rangeMask(image.width,image.height).toDataURL():null,foreground:foregroundURL(),model:$('semanticModel').value,positive:structuredClone(positive),negative:structuredClone(negative),hints:JSON.stringify([positive,negative]),requestId:semanticRequestId(),options:[],selected:-1,...extra}}
function semanticDrawOptions(state){
 $('semanticGrid').replaceChildren();
 state.options.forEach((option,index)=>{
  const button=document.createElement('button'),thumb=document.createElement('canvas'),label=document.createElement('span');thumb.width=300;thumb.height=220;
  const x=thumb.getContext('2d'),scale=Math.min(300/image.width,220/image.height),w=image.width*scale,h=image.height*scale,left=(300-w)/2,top=(220-h)/2;
  x.drawImage(cutout||image,left,top,w,h);x.globalAlpha=.5;x.drawImage(option.canvas,left,top,w,h);x.globalAlpha=1;
  if(state.point){x.fillStyle='#ee604c';x.beginPath();x.arc(left+state.point[0]*scale,top+state.point[1]*scale,3,0,Math.PI*2);x.fill()}
  label.textContent=option.label||'范围 '+(index+1);button.type='button';button.setAttribute('aria-pressed','false');button.append(thumb,label);
  button.onclick=()=>{state.selected=index;for(const[i,b]of[...$('semanticGrid').children].entries()){b.classList.toggle('active',i===index);b.setAttribute('aria-pressed',String(i===index))}$('semanticConfirm').disabled=false};$('semanticGrid').append(button);
 });
}
function semanticCancel(){if(semanticPending)semanticAbortServer(semanticState);semanticStopLoading();semanticVersion++;semanticController?.abort();semanticController=null;if(semanticPending){busy=false;semanticPending=false}semanticState=null;semanticDialog.close();$('semanticGrid').replaceChildren();$('semanticConfirm').disabled=true;status('已取消候选预览，原选区保留');render()}
$('semanticClose').onclick=semanticCancel;semanticDialog.addEventListener('cancel',e=>{e.preventDefault();semanticCancel()});
semanticButton.onclick=()=>{
 if(busy)return status('正在处理，请稍候再切换');
 semanticEnabled=!semanticEnabled;semanticButton.classList.toggle('active',semanticEnabled);semanticButton.setAttribute('aria-pressed',String(semanticEnabled));
 if(semanticEnabled)document.querySelector('[data-tool=seamPoint]').click();
 render();status(semanticEnabled?semanticModelName()+' 候选选片已开启：用保留／去除在目标内部点一下，再从预览中确认范围':'已关闭候选选片，恢复原来的保留／去除工具');
};
async function semanticAsk(point,remove){
 if(!image||busy)return;
 if(editingBackground)return status('请先完成背景修正，再使用候选选片');
 if(!point.every(Number.isFinite)||point[0]<0||point[1]<0||point[0]>=image.width||point[1]>=image.height||!rangeHas(point))return status('请在图片及识别范围内部点击');
 if(seamAnchor||poly.length)return status('请先完成或取消当前描边');
 const id=++semanticVersion,state=semanticSnapshot({point:point.slice(),remove,action:'candidate'});
 const scope=recognitionRange?rangeBinary(image.width,image.height):null;
 semanticState=state;busy=true;semanticPending=true;semanticController=new AbortController();
 $('semanticGrid').replaceChildren();$('semanticConfirm').disabled=true;$('semanticConfirm').textContent=remove?'确认去除此区域':'确认保留此区域';$('semanticTitle').textContent=semanticModelName(state.model)+' · '+(remove?'选择要去除的衣片':'选择要保留的衣片');
 $('semanticLoading').setAttribute('aria-busy','true');semanticStartLoading(state);semanticDialog.showModal();
 try{
  const response=await fetch('/api/semantic/candidates',{method:'POST',headers:{'Content-Type':'application/json'},signal:semanticController.signal,body:JSON.stringify({image:imageURL,point,model:state.model,request_id:state.requestId,scope:state.scopeMask,foreground:state.foreground,negative:remove?[]:state.negative.filter(p=>Math.hypot(p[0]-point[0],p[1]-point[1])>.5),smooth:+$('smooth').value})});
  const data=await response.json();if(!response.ok||data.error)throw Error(data.error||'候选识别未完成');if(id===semanticVersion)semanticStopLoading();
  if(id!==semanticVersion||state.source!==image)return;
  if(!semanticCurrent(state))throw Error('图片、选区或范围已变化，请关闭后重新点击');
  if(!Array.isArray(data.candidates)||data.candidates.length>6)throw Error('候选数据无效');
  for(const option of data.candidates){
   const im=await bitmap(option.mask);if(id!==semanticVersion||state.source!==image)return;
   if(im.width!==image.width||im.height!==image.height)throw Error('候选尺寸与图片不一致');
   const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(im,0,0);const pixels=x.getImageData(0,0,c.width,c.height);let area=0;
   for(let i=0;i<pixels.data.length;i+=4){const alpha=pixels.data[i]>127&&(!scope||scope[i/4])?255:0;pixels.data.set([97,102,230,alpha],i);if(alpha)area++}
   const at=(Math.floor(point[1])*c.width+Math.floor(point[0]))*4+3;if(!area||!pixels.data[at])continue;
   x.putImageData(pixels,0,0);state.options.push({canvas:c,area});
  }
  state.options.sort((a,b)=>a.area-b.area);
  if(!state.options.length)throw Error('没有包含点击位置的有效候选；可换一个内部点，或关闭候选选片使用描边');
  semanticDrawOptions(state);
  $('semanticLoading').textContent='找到 '+state.options.length+' 个范围；紫色是将要'+(remove?'去除':'保留')+'的区域。确认后可继续钢笔修边或涂抹。';
 }catch(error){if(id===semanticVersion&&error.name!=='AbortError'){$('semanticLoading').textContent=error.message;status('候选识别未完成，原选区保留：'+error.message)}}
 finally{if(id===semanticVersion){semanticStopLoading();busy=false;semanticPending=false;semanticController=null;$('semanticLoading').setAttribute('aria-busy','false');render()}}
}
$('semanticConfirm').onclick=async()=>{
 const state=semanticState,option=state?.options[state.selected];if(!option||busy)return;
 if(!semanticCurrent(state))return $('semanticLoading').textContent='选区或范围已变化，请关闭预览后重新点击；旧候选没有应用。';
 if(state.action==='refine'&&state.selected===0){semanticCancel();return status('已保留原选区，未应用精修')}
 const id=semanticVersion;busy=true;semanticPending=true;$('semanticConfirm').disabled=true;
 try{
  const next=currentPixels(),incoming=option.canvas.getContext('2d').getImageData(0,0,image.width,image.height).data;
  for(let i=0;i<incoming.length;i+=4){if(state.action==='refine')next.data.set([97,102,230,incoming[i+3]],i);else if(incoming[i+3])next.data.set([97,102,230,state.remove?0:255],i)}
  const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d');const gray=x.createImageData(c.width,c.height);
  for(let i=0;i<gray.data.length;i+=4)gray.data.set([next.data[i+3],next.data[i+3],next.data[i+3],255],i);x.putImageData(gray,0,0);
  const data=await(await api('/api/paths',{mask:c.toDataURL(),smooth:+$('smooth').value})).json();
  if(id!==semanticVersion||!semanticCurrent(state))throw Error('选区已变化，未应用旧候选');
  const isKept=p=>next.data[(Math.floor(p[1])*image.width+Math.floor(p[0]))*4+3]>127;
  const unique=points=>[...new Map(points.map(p=>[JSON.stringify(p),p])).values()];const nextPositive=unique([...state.positive,...(state.action!=='refine'&&!state.remove?[state.point]:[])]).filter(isKept),nextNegative=unique([...state.negative,...(state.action!=='refine'&&state.remove?[state.point]:[])]).filter(p=>!isKept(p));
  checkpoint();if(state.action!=='refine')jointReset();seamClearChoices();mc.putImageData(next,0,0);paths=smoothPaths(data.paths);poly=[];activeNode=null;positive=nextPositive;negative=nextNegative;candidates=[];candidateIndex=0;resetCorrections();updateCandidate();
  semanticDialog.close();semanticState=null;$('semanticGrid').replaceChildren();status(state.action==='refine'?'已应用受限精修；原有保留／去除提示已保留，Ctrl Z 撤销。':'已'+(state.remove?'去除':'追加保留')+'确认的区域；可继续点选其他部位、钢笔修边，或完成切片。Ctrl Z 撤销。');render();
 }catch(error){if(id===semanticVersion){$('semanticLoading').textContent=error.message;$('semanticConfirm').disabled=false}}
 finally{if(id===semanticVersion){busy=false;semanticPending=false;render()}}
};
async function semanticRefine(){
 if(!image||busy)return;if(editingBackground)return status('请先完成背景修正，再精修裁片');
 if(!currentPixels().data.some((v,i)=>i%4===3&&v>127))return status('请先选择目标区域，再运行 SAM 精修');
 const id=++semanticVersion,state=semanticSnapshot({action:'refine',remove:false});semanticState=state;busy=true;semanticPending=true;semanticController=new AbortController();
 $('semanticGrid').replaceChildren();$('semanticConfirm').disabled=true;$('semanticConfirm').textContent='确认精修';$('semanticTitle').textContent='SAM2 · 受限精修对比';$('semanticLoading').textContent='正在本地调整边缘；原选区保持不变…';$('semanticLoading').setAttribute('aria-busy','true');semanticDialog.showModal();
 try{
  const response=await fetch('/api/refine',{method:'POST',headers:{'Content-Type':'application/json'},signal:semanticController.signal,body:JSON.stringify({image:imageURL,mask:state.base,bounded:true,scope:state.scopeMask,foreground:state.foreground,positive:state.positive,negative:state.negative,smooth:+$('smooth').value})});
  const data=await response.json();if(!response.ok||data.error)throw Error(data.error||'精修未完成');if(id!==semanticVersion)return;if(!semanticCurrent(state))throw Error('图片、前景或选区已变化，请重新精修');
  for(const[source,label]of[[state.base,'原选区（保持）'],[data.mask,'受限精修结果']]){
   const im=await bitmap(source);if(id!==semanticVersion)return;if(im.width!==image.width||im.height!==image.height)throw Error('精修尺寸与原图不一致');
   const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(im,0,0);const pixels=x.getImageData(0,0,c.width,c.height);let area=0;
   for(let i=0;i<pixels.data.length;i+=4){const a=pixels.data[i];pixels.data.set([97,102,230,a],i);if(a>127)area++}x.putImageData(pixels,0,0);state.options.push({canvas:c,area,label});
  }
  semanticDrawOptions(state);$('semanticLoading').textContent='仅允许边缘带内调整'+(data.refinement?.radius?'（'+data.refinement.radius+'px）':'')+'。先对比，再确认；取消会保留原选区。';
 }catch(error){if(id===semanticVersion&&error.name!=='AbortError'){$('semanticLoading').textContent=error.message;status('精修未应用：'+error.message)}}
 finally{if(id===semanticVersion){busy=false;semanticPending=false;semanticController=null;$('semanticLoading').setAttribute('aria-busy','false');render()}}
}
const semanticLegacyRefine=$('refineSelection').onclick;
$('refineSelection').onclick=()=>semanticEnabled?semanticRefine():semanticLegacyRefine();$('refineSelection').title='开启候选选片后使用受限精修对比；关闭后沿用原精修';
const semanticDown=canvas.onpointerdown;canvas.onpointerdown=e=>{
 if(semanticEnabled&&image&&!space&&['seamPoint','seamRemove'].includes(tool)&&e.button===0){e.preventDefault();if(!busy)semanticAsk(pos(e),tool==='seamRemove');return}return semanticDown(e);
};
const semanticLoad=loadImage;loadImage=async function(url){if(semanticPending)semanticAbortServer(semanticState);semanticStopLoading();semanticVersion++;semanticController?.abort();if(semanticPending){busy=false;semanticPending=false}semanticState=null;if(semanticDialog.open)semanticDialog.close();return semanticLoad(url)};
const semanticRender=render;render=function(){semanticRender();const active=semanticEnabled&&['seamPoint','seamRemove'].includes(tool);semanticModelLabel.hidden=!active;if(active){$('keepOnly').hidden=true;$('seamModelAssist').hidden=true;$('seamCandidate').hidden=true;$('toolCaption').textContent=semanticModelName()+' · '+(tool==='seamRemove'?'去除':'保留')}};
