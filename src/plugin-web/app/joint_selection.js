/* Keep and remove are cumulative prompts for the same local segmentation.
   No-model deployment: joint recognition defaults OFF; restoring a project must
   not re-enable it (it would call the hidden local model endpoint). */
let jointEnabled=false,jointState={positive:[],negative:[]},jointImage=null,jointRequest=0,jointTimer=null,jointPending=false,jointQueue=[];
const jointNotice=document.createElement('div');jointNotice.id='jointNotice';jointNotice.setAttribute('role','status');jointNotice.setAttribute('aria-live','polite');jointNotice.hidden=true;
jointNotice.style.cssText='position:fixed;z-index:1000;top:175px;left:50%;transform:translateX(-50%);max-width:560px;padding:14px 20px;border:1px solid #87ad96;border-radius:8px;background:#f5fff8;color:#174c35;box-shadow:0 4px 20px #0002;pointer-events:none;white-space:pre-line';
document.body.append(jointNotice);
function jointMessage(message,loading=false){
 clearTimeout(jointTimer);jointNotice.textContent=(loading?'◌ 正在识别…\n':'')+message;jointNotice.hidden=false;jointNotice.setAttribute('aria-busy',String(loading));status(message);
 if(!loading)jointTimer=setTimeout(()=>{jointNotice.hidden=true},6500);
}
function jointReset(){jointRequest++;jointQueue=[];if(jointPending){jointPending=false;busy=false}if(jointState.positive.length||jointState.negative.length){positive=[];negative=[]}jointState={positive:[],negative:[]};jointImage=image;clearTimeout(jointTimer);jointNotice.hidden=true}
function jointSyncButton(){
 seamAssistButton.textContent='联合智能识别：'+(jointEnabled?'开':'关');seamAssistButton.setAttribute('aria-pressed',String(jointEnabled));seamAssistButton.title='开启：优先按稳定接缝选衣片，接缝不足时用保留／去除提示联合约束本地模型；绿色保留，红色排除。新选区重置提示。';
 $('seamStrength').closest('label').hidden=jointEnabled;$('seamCandidate').hidden=jointEnabled;
 document.querySelector('[data-tool=seamPoint]').title=jointEnabled?'在要保留的衣片内部点击或划线；会记住之前的保留与排除提示':'点击或划线，按图像接缝选区';
 document.querySelector('[data-tool=seamRemove]').title=jointEnabled?'在误选部位内部点击或划线，作为排除提示重新识别；保留提示继续生效':'沿接缝去除识别到的区域';
}
jointSyncButton();seamAssistButton.onclick=()=>{
 if(busy)return jointMessage('正在识别，请等待完成后切换');
 if(document.getElementById('wholeGarment')?.hidden)return jointMessage('当前部署未包含模型，联合识别保持关闭');
 jointEnabled=!jointEnabled;jointReset();jointSyncButton();render();jointMessage(jointEnabled?'已开启联合识别：先在目标内部保留，再在误选的帽子、袖子内部去除；可继续补点':'已切换到接缝点选');
};
function jointPanelCandidate(state,{ignoreRange=false}={}){
 const m=seamGeometry(),union=new Uint8Array(m.w*m.h);
 let barriers=ignoreRange?rangeSeamBarrier():seamBarrier();
 if(ignoreRange){const allowed=selectionForeground();if(allowed){barriers=barriers?Uint8Array.from(barriers):new Uint8Array(union.length);for(let i=0;i<allowed.length;i++)if(!allowed[i])barriers[i]=1}}
 const scaled=points=>points.map(p=>p.map(v=>v*seamScale)),avoid=scaled(state.negative);
 const at=p=>Math.min(m.h-1,Math.round(p[1]))*m.w+Math.min(m.w-1,Math.round(p[0]));
 for(const point of scaled(state.positive)){
  if(union[at(point)])continue;
  const part=SeamGeometry.panelRegion(m,point,{barriers,avoid});if(!part)return null;
  for(let i=0;i<union.length;i++)if(part.mask[i])union[i]=1;
 }
 if(avoid.some(p=>union[at(p)]))return null;
 const small=document.createElement('canvas');small.width=m.w;small.height=m.h;const sx=small.getContext('2d'),pixels=sx.createImageData(m.w,m.h);
 for(let i=0;i<union.length;i++)pixels.data.set([union[i]?255:0,union[i]?255:0,union[i]?255:0,255],i*4);sx.putImageData(pixels,0,0);
 const full=document.createElement('canvas');full.width=image.width;full.height=image.height;const x=full.getContext('2d');x.drawImage(small,0,0,full.width,full.height);
 if(recognitionRange&&!ignoreRange){const scope=rangeBinary(full.width,full.height),before=currentPixels().data,d=x.getImageData(0,0,full.width,full.height);for(let i=0;i<scope.length;i++)if(!scope[i])d.data.set([before[i*4+3],before[i*4+3],before[i*4+3],255],i*4);x.putImageData(d,0,0);sx.drawImage(full,0,0,m.w,m.h);const merged=sx.getImageData(0,0,m.w,m.h).data;for(let i=0;i<union.length;i++)union[i]=merged[i*4]>127?1:0}
 return {mask:full.toDataURL(),paths:SeamGeometry.contours(union,m.w,m.h,Math.max(.5,+$('smooth').value*seamScale)).map(c=>c.map(p=>p.map(v=>v/seamScale))),score:1,engine:'seam-panel'};
}
async function jointRecognize(points,remove){
 if(!image)return;
 if(busy){
  if(jointPending&&jointQueue.length<8){jointQueue.push({points:points.map(p=>p.slice()),remove});return jointMessage('本次'+(remove?'去除':'保留')+'已排队，当前识别完成后自动处理。',true)}
  return jointMessage('正在处理，请稍候再操作',true);
 }
 if(jointImage!==image)jointReset();
 if(points.some(p=>p.length!==2||!p.every(Number.isFinite)||p[0]<0||p[1]<0||p[0]>=image.width||p[1]>=image.height))return jointMessage('请在图片内部点击或划线，原选区未改动');
 if(points.some(p=>!rangeHas(p)))return jointMessage('请在手动识别范围内部操作，或先取消范围限制');
 const previous=structuredClone(jointState),sampled=SeamGeometry.sampleStroke(points,6);
 let next;try{next=JointPrompts.add(jointState,sampled,remove)}catch(error){return jointMessage(error.message)}
 if(!next.positive.length)return jointMessage('请先用「保留＋」点一下要留下的衣片，再用「去除－」排除误选部位');
 checkpoint();jointState=next;jointImage=image;
 const source=image,id=++jointRequest;busy=true;jointPending=true;seamClearChoices();
 jointMessage('正在结合 '+next.positive.length+' 处保留和 '+next.negative.length+' 处排除提示，先检查裁片接缝。',true);render();
 try{
  await new Promise(resolve=>requestAnimationFrame(resolve));if(id!==jointRequest||source!==image)return;
  const panel=jointPanelCandidate(next);let data;
  if(panel)data={candidates:[panel]};
  else{
   jointMessage('接缝未完整闭合，正在结合保留／去除提示运行本地模型。',true);
   const response=await api('/api/segment',{image:imageURL,positive:next.positive,negative:next.negative,box:regionBox,smooth:+$('smooth').value});
   data=await response.json();if(!response.ok||data.error)throw Error(data.error||'本地识别服务未完成');
  }
  if(id!==jointRequest||source!==image)return;
  const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d',{willReadFrequently:true}),valid=[];
  for(const option of data.candidates?.length?data.candidates:[data]){
   const img=await bitmap(option.mask);if(id!==jointRequest||source!==image)return;
   x.clearRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);
   if(JointPrompts.satisfied(x.getImageData(0,0,c.width,c.height).data,c.width,c.height,next))valid.push(option);
  }
  if(!valid.length){jointMessage('模型未能同时满足保留和去除提示，原选区未改动。提示已记住，可继续补点；若提示点错了请撤销。');return}
  // The backend chooses a plausible smaller part; a high SAM score may mean a whole garment.
  // Keep prompt validation above: never honor a preferred mask that contradicts a user hint.
  const preferred=data.candidates?.[data.index];
  valid.sort((a,b)=>Number(b===preferred)-Number(a===preferred)||(b.score||0)-(a.score||0));
  const selectedMask=await bitmap(valid[0].mask);if(id!==jointRequest||source!==image)return;
  mc.clearRect(0,0,mask.width,mask.height);mc.drawImage(selectedMask,0,0,mask.width,mask.height);
  const pixels=currentPixels();for(let i=0;i<pixels.data.length;i+=4){pixels.data[i+3]=pixels.data[i];pixels.data[i]=97;pixels.data[i+1]=102;pixels.data[i+2]=230}mc.putImageData(pixels,0,0);
  paths=smoothPaths(valid[0].paths);positive=structuredClone(next.positive);negative=structuredClone(next.negative);poly=[];activeNode=null;resetCorrections();
  candidates=valid;candidateIndex=0;updateCandidate();
  jointMessage(panel?'已按闭合接缝选中衣片，未扩展为整件服装。可继续保留其他衣片或去除误选。':'已按全部保留／去除提示更新选区。请检查接缝；漏选继续保留，误选继续去除，Ctrl Z 撤销。');
 }catch(error){if(id===jointRequest&&source===image){jointState=previous;jointMessage('联合识别未完成：'+error.message+'；原选区保留，可重试')}}
 finally{if(id===jointRequest){busy=false;jointPending=false;render();const next=jointQueue.shift();if(next)Promise.resolve().then(()=>jointRecognize(next.points,next.remove))}}
}
const jointDown=canvas.onpointerdown;canvas.onpointerdown=e=>{
 if(jointEnabled&&image&&busy&&e.button===0&&!space&&['seamPoint','seamRemove'].includes(tool)){
  e.preventDefault();if(jointPending){canvas.setPointerCapture(e.pointerId);seamActiveStroke={remove:tool==='seamRemove',points:[pos(e)]};render()}
  else jointMessage('正在处理图片，请完成后再操作',true);return;
 }
 return jointDown(e);
};
const jointCheckpoint=checkpoint;checkpoint=function(){jointCheckpoint();const h=history.at(-1);if(h)h.jointPrompts=structuredClone(jointState)};
const jointUndo=$('undo').onclick;$('undo').onclick=async()=>{
 if(busy)return jointMessage('正在识别，请完成后再撤销');
 const h=history.at(-1),length=history.length;await jointUndo();
 if(history.length<length){jointState=h.jointPrompts?structuredClone(h.jointPrompts):{positive:[],negative:[]};jointImage=image;render()}
};
for(const id of ['clear','newSelection','commit']){const handler=$(id).onclick;$(id).onclick=async function(...args){if(busy)return jointMessage('正在识别，请完成后再操作');const result=await handler.apply(this,args);jointReset();render();return result}}
const jointOnly=$('keepOnly').onclick;$('keepOnly').onclick=()=>{if(busy)return jointMessage('正在识别，请完成后再操作');jointReset();return jointOnly()};
const jointLoad=loadImage;loadImage=async function(url){jointReset();return jointLoad(url)};
document.addEventListener('click',e=>{if(e.target.closest('#pieces'))jointReset()},true);
const jointDownload=download;download=function(blob,name){
 if(blob.type==='application/json'&&name.endsWith('.json')){
  const state={enabled:jointEnabled,prompts:structuredClone(jointState),applied:{positive:structuredClone(positive),negative:structuredClone(negative)}};
  return blob.text().then(text=>{const data=JSON.parse(text);if(data.version===1&&data.draft&&Array.isArray(data.pieces))data.jointSelection=state;return jointDownload(new Blob([JSON.stringify(data)],{type:blob.type}),name)}).catch(e=>{jointMessage('工程保存未完成：'+e.message);throw e});
 }else return jointDownload(blob,name);
};
const jointProject=$('projectFile').onchange;$('projectFile').onchange=async e=>{
 const file=e.target.files?.[0];if(!file)return;
 try{
  const data=JSON.parse(await file.text());await jointProject(e);const saved=data.jointSelection;if(!saved)return;
  const validate=state=>state&&['positive','negative'].every(k=>Array.isArray(state[k])&&state[k].length<=64&&state[k].every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&p[0]>=0&&p[1]>=0&&p[0]<image.width&&p[1]<image.height))&&state.positive.length+state.negative.length<=64;
  if(!validate(saved.prompts)||!validate(saved.applied))throw Error('联合识别提示格式无效');
  jointState=structuredClone(saved.prompts);positive=structuredClone(saved.applied.positive);negative=structuredClone(saved.applied.negative);jointImage=image;jointEnabled=false;jointSyncButton();render();status('工程已恢复，包含保留／去除联合识别提示；当前部署未包含模型，联合识别保持关闭');
 }catch(error){jointMessage('工程提示恢复未完成：'+error.message)}
};
const jointRender=render;render=function(){
 jointRender();if(!jointEnabled||jointImage!==image)return;ctx.save();
 for(const [key,color] of [['positive','#17a86b'],['negative','#d74755']])for(const [x,y] of jointState[key]){
  ctx.beginPath();ctx.arc(x,y,5/zoom,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();ctx.lineWidth=1.5/zoom;ctx.strokeStyle='white';ctx.stroke();
 }
 ctx.restore();
};
