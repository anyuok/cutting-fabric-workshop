/* Pure browser seam selection and magnetic pen; shares saved-piece/PSD paths. */
const seamPanel=document.createElement('section');seamPanel.id='seamPanel';
seamPanel.innerHTML='<h3>接缝裁剪</h3><button data-tool="seamPoint">◉ 接缝内部点选</button><button data-tool="seamRemove">⊖ 接缝整块去除</button><button data-tool="seamPen">⌁ 磁性钢笔沿缝描边</button><button data-tool="seamGuide">╱ 补一段接缝分隔线</button><button id="seamCandidate" disabled>暂无接缝候选</button><button id="seamUndoGuide" disabled>撤销最近补缝</button><label>停缝强度（选不满请调高） <output id="seamStrengthValue">24</output><input id="seamStrength" type="range" min="8" max="70" value="24"></label><p class="note">内部点选会扩展到可见边线；串片时降低数值，碎片太多时提高。弱接缝可先补一小段分隔线再点选；复杂边界可用磁性钢笔在拐点落点。候选只替换本次点选，保留其他已选区域。Alt＋点击强制直线。此工具在浏览器计算，无需训练。</p><button id="seamFinish">闭合当前裁片 / Enter</button><button id="seamBack">撤销一个定位点 / Ctrl Z</button><button id="seamCancel">取消当前描边 / Esc</button><p id="seamInfo" aria-live="polite">先上传图片，再点选部位或沿拼接线落点。</p>';
document.querySelector('[data-tool=box]').before(seamPanel);
const seamChoiceGallery=document.createElement('div');seamChoiceGallery.id='seamChoiceGallery';seamChoiceGallery.hidden=true;$('previewPanel').append(seamChoiceGallery);
let seamMap=null,seamImage=null,seamScale=1,seamSegments=[],seamAnchor=null,seamHover=null,seamLastMove=0;
let seamDraftMode=null;
let seamGuides=[],seamChoices=[],seamChoiceIndex=0,seamChoiceBase=null,seamChoiceRemove=false;
let seamResumeTool=null;
let seamKeepOnly=false,seamAssistId=0,seamChoiceTouched=false,seamChoiceRecorded=false,seamAssistPoints=null;
const seamTools=['seamPoint','seamRemove','seamPen','seamGuide'];
function seamReset(){seamSegments=[];seamAnchor=null;seamHover=null;seamDraftMode=null;$('seamInfo').textContent='点选部位内部，或用磁性钢笔沿接缝拐点落点。'}
function seamGeometry(){
 if(seamMap&&seamImage===image)return seamMap;
 const scale=Math.min(1,900/Math.max(image.width,image.height)),c=document.createElement('canvas');c.width=Math.max(1,Math.round(image.width*scale));c.height=Math.max(1,Math.round(image.height*scale));const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(image,0,0,c.width,c.height);seamMap=SeamGeometry.build(x.getImageData(0,0,c.width,c.height).data,c.width,c.height);seamImage=image;seamScale=scale;return seamMap;
}
function seamTrace(a,b,straight=false){if(straight)return[a.slice(),b.slice()];const m=seamGeometry();return SeamGeometry.magnetic(m,a.map(v=>v*seamScale),b.map(v=>v*seamScale),8).map(p=>p.map(v=>v/seamScale))}
function seamDraft(){return seamSegments.flatMap((segment,i)=>i?segment.slice(1):segment)}
function seamBarrier(){
 if(!seamGuides.length)return null;const m=seamGeometry(),c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d');x.strokeStyle='white';x.lineWidth=3;x.lineCap='round';
 for(const line of seamGuides){x.beginPath();line.forEach((p,i)=>i?x.lineTo(p[0]*seamScale,p[1]*seamScale):x.moveTo(p[0]*seamScale,p[1]*seamScale));x.stroke()}
 const pixels=x.getImageData(0,0,m.w,m.h).data,b=new Uint8Array(m.w*m.h);for(let i=0;i<b.length;i++)b[i]=pixels[i*4+3]>32?1:0;return b;
}
function seamClearChoices(){seamAssistId++;seamChoices=[];seamChoiceBase=null;seamChoiceTouched=false;seamChoiceRecorded=false;seamAssistPoints=null;$('seamCandidate').disabled=true;$('seamCandidate').textContent='暂无接缝候选';seamChoiceGallery.hidden=true;seamChoiceGallery.replaceChildren()}
function seamDrawChoices(){
 seamChoiceGallery.replaceChildren();seamChoiceGallery.hidden=!seamChoices.length;const m=seamGeometry();
 seamChoices.forEach((choice,index)=>{
  const c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d'),pixels=x.createImageData(m.w,m.h);let left=m.w,top=m.h,right=0,bottom=0;
  for(let i=0;i<choice.mask.length;i++)if(choice.mask[i]){pixels.data.set([255,255,255,255],i*4);const col=i%m.w,row=Math.floor(i/m.w);left=Math.min(left,col);right=Math.max(right,col+1);top=Math.min(top,row);bottom=Math.max(bottom,row+1)}
  x.putImageData(pixels,0,0);x.globalCompositeOperation='source-in';x.drawImage(image,0,0,m.w,m.h);
  const button=document.createElement('button'),thumb=document.createElement('canvas'),label=document.createElement('span');thumb.width=76;thumb.height=90;const scale=Math.min(70/Math.max(1,right-left),84/Math.max(1,bottom-top)),width=(right-left)*scale,height=(bottom-top)*scale;thumb.getContext('2d').drawImage(c,left,top,right-left,bottom-top,(76-width)/2,(90-height)/2,width,height);label.textContent=(index+1)+' · '+(choice.kind||'阈值 '+choice.threshold);button.append(thumb,label);button.title='点击使用此接缝候选；只替换本次点选，不覆盖其他已选部位';button.onclick=()=>seamUseChoice(index);seamChoiceGallery.append(button);
 });
}
function seamMaskPaths(){
 const m=seamGeometry(),c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(mask,0,0,m.w,m.h);const data=x.getImageData(0,0,m.w,m.h).data,binary=new Uint8Array(m.w*m.h);for(let i=0;i<binary.length;i++)binary[i]=data[4*i+3]>127?1:0;
 return SeamGeometry.contours(binary,m.w,m.h,Math.max(.5,+$('smooth').value)).map(c=>c.map(p=>p.map(v=>v/seamScale)));
}
function seamApply(incoming,remove=false,exactPath=null,record=true){
 if(record)checkpoint();mc.globalCompositeOperation=remove?'destination-out':'source-over';mc.drawImage(incoming,0,0,mask.width,mask.height);mc.globalCompositeOperation='source-over';
 paths=exactPath&&!remove? [exactPath] :seamMaskPaths();
 positive=[];negative=[];poly=[];candidates=[];regionBox=null;activeNode=null;resetCorrections();render();
}
function seamContourChoice(paths,kind){
 const m=seamGeometry(),c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d');for(const path of paths){x.beginPath();drawPath(x,path);x.fill()}
 const pixels=x.getImageData(0,0,m.w,m.h).data,binary=new Uint8Array(m.w*m.h);let area=0;for(let i=0;i<binary.length;i++)if(pixels[i*4+3]>127){binary[i]=1;area++}
 return area>=Math.max(12,m.w*m.h*.0002)&&area<=m.w*m.h*.65?{mask:binary,area,kind}:null;
}
function seamCaptureBase(remove){
 seamResumeTool=remove?'seamRemove':'seamPoint';
 seamChoiceBase=document.createElement('canvas');seamChoiceBase.width=mask.width;seamChoiceBase.height=mask.height;
 const x=seamChoiceBase.getContext('2d');x.drawImage(mask,0,0);
 if(remove){
  const pixels=x.getImageData(0,0,mask.width,mask.height);let n=0;for(let i=3;i<pixels.data.length;i+=4)if(pixels.data[i]>40)n++;
  if(!n&&foreground&&!editingBackground){
   const g=document.createElement('canvas');g.width=mask.width;g.height=mask.height;const gx=g.getContext('2d',{willReadFrequently:true});gx.drawImage(foreground,0,0,g.width,g.height);
   const fg=gx.getImageData(0,0,g.width,g.height).data;
   for(let i=0;i<fg.length;i+=4)if(fg[i]>80){pixels.data[i]=97;pixels.data[i+1]=102;pixels.data[i+2]=230;pixels.data[i+3]=255}
   x.putImageData(pixels,0,0);
  }
 }
 if(seamKeepOnly&&!remove){if(typeof recognitionRange!=='undefined'&&recognitionRange){x.globalCompositeOperation='destination-out';x.drawImage(rangeMask(mask.width,mask.height),0,0);x.globalCompositeOperation='source-over'}else x.clearRect(0,0,mask.width,mask.height)}
 seamChoiceRemove=remove;seamChoiceTouched=false;
}
function seamPushChoice(choice,seed){
 if(!choice?.mask)return;
 if(seamChoices.some(r=>Math.abs(r.area-choice.area)/Math.max(r.area,choice.area)<.08&&(r.kind||'')===(choice.kind||'')))return;
 const stats=SeamGeometry.choiceStats(seamGeometry(),choice.mask,{seed,coverage:choice.coverage});
 let score=stats.score;const kind=choice.kind||'';
 if(kind.includes('模型'))score*=.7;else if(kind.includes('整片')||kind.includes('剩余')||kind.includes('颜色')){
  const geo=seamGeometry();
  score=Math.log(1+stats.area)*(.45+Math.min(1.6,(stats.compact||0)*3.2))/(1+Math.max(0,stats.area/(geo.w*geo.h)-.5)*10)*(0.75+Math.min(1.1,(stats.boundary+2)/18));
  if(seed){const x=Math.round(seed[0]),y=Math.round(seed[1]);if(x<0||y<0||x>=geo.w||y>=geo.h||!choice.mask[y*geo.w+x])score*=.05}
 }else if(kind.includes('明缝')||kind.includes('短断缝'))score*=1.12;else if(kind.includes('连续')||kind.includes('长轴'))score*=.8;else if(kind.includes('沿线'))score*=1.2;else if(kind.includes('裁边'))score*=1.1;
 if(seamChoiceRemove){const scope=typeof selectionScope==='function'?selectionScope():null;if(scope){let inside=0,all=0;for(let i=0;i<scope.length;i++)if(scope[i]){all++;if(choice.mask[i])inside++}if(all&&inside/all>.32)score*=.35;else if(all&&inside/all<.08)score*=.55}}
 choice.score=score;choice.boundary=stats.boundary;choice.compact=stats.compact;seamChoices.push(choice);
}
function seamRankChoices(){
 const m=seamGeometry(),panels=seamChoices.filter(c=>/整片停缝|剩余整片|颜色整片/.test(c.kind||''));
 const edge=seamChoices.find(c=>/连续|长轴/.test(c.kind||''));
 function spanX(mask){let x0=m.w,x1=0;for(let i=0;i<mask.length;i++)if(mask[i]){const x=i%m.w;if(x<x0)x0=x;if(x>x1)x1=x}return (x1-x0)/m.w}
 function spanY(mask){let y0=m.h,y1=0;for(let i=0;i<mask.length;i++)if(mask[i]){const y=(i-(i%m.w))/m.w;if(y<y0)y0=y;if(y>y1)y1=y}return (y1-y0)/m.h}
 const seedY=seamAssistPoints?.[0]?seamAssistPoints[0][1]*seamScale:m.h/2;
 for(const choice of seamChoices){
  const sx=spanX(choice.mask),kind=choice.kind||'';
  if(sx>0.6&&/短断缝|明缝/.test(kind))choice.score=(choice.score||0)*0.28;
  if(/连续|长轴/.test(kind)&&choice.area<m.w*m.h*.025)choice.score=(choice.score||0)*0.4;
  if(/明缝/.test(kind)&&seedY<m.h*.36&&choice.area>m.w*m.h*.015)choice.score=(choice.score||0)*1.85;
 }
 for(const panel of panels){
  const sx=spanX(panel.mask),sy=spanY(panel.mask);
  if(sx>0.6)panel.score=(panel.score||0)*0.35;
  if(seedY<m.h*.32&&sy>0.42)panel.score=(panel.score||0)*0.3;
  if(edge&&panel.area>edge.area*1.08&&panel.area<edge.area*1.42){
   const ps=SeamGeometry.choiceStats(m,panel.mask),es=SeamGeometry.choiceStats(m,edge.mask);
   if(ps.inner<es.inner*1.3&&ps.boundary>=es.boundary*.65)panel.score=(panel.score||0)*1.28;
  }
  const compact=SeamGeometry.choiceStats(m,panel.mask).compact||0;
  if(/颜色/.test(panel.kind||'')&&compact<0.05)panel.score=(panel.score||0)*0.22;
  if(!seamChoiceRemove&&/整片停缝|剩余整片/.test(panel.kind||'')&&sx<=0.55&&compact>0.04)panel.score=(panel.score||0)*1.85;
  if(!seamChoiceRemove&&edge&&panel.area>edge.area*2.5&&compact>0.06&&sx<=0.62)panel.score=(panel.score||0)*1.7;
  if(!seamChoiceRemove&&edge&&panel.area>edge.area*4&&sx<=0.7&&compact>0.03)panel.score=Math.max(panel.score||0,(edge.score||0)*1.35);
  if(!seamChoiceRemove&&edge&&panel.area>edge.area*8&&sx<=0.62&&compact>0.055&&(panel.score||0)>2)panel.score=Math.max(panel.score||0,(edge.score||0)*1.25);
 }
 if(seamChoiceRemove){
  const seeded=panels.filter(p=>p.mask&&p.area);
  const minArea=m.w*m.h*.015;
  if(seeded.length>1){
   const small=Math.min(...seeded.map(p=>p.area));
   for(const panel of seeded)if(panel.area>small*3.5&&small>minArea)panel.score=(panel.score||0)*0.3;
  }
  if(edge){
   for(const panel of panels){
    const sx=spanX(panel.mask);
    if(panel.area>edge.area*2&&panel.area<m.w*m.h*.08&&sx<=0.45)panel.score=Math.max(panel.score||0,(edge.score||0)*1.7);
   }
  }
 }
 // A closed network of visible fine seams is stronger evidence than a radial
 // estimate of similar size; the latter can win on a few bright shoulder spikes.
 const fine=seamChoices.find(c=>c.kind==='细缝闭合');
 if(fine&&edge&&fine.area>=edge.area*.5&&fine.area<=edge.area*1.5&&fine.score>=edge.score*.5)fine.score=Math.max(fine.score,edge.score+.01);
 seamChoices.sort((a,b)=>(b.score||0)-(a.score||0));
}
function seamBeginChoices(remove){
 if(!seamChoiceBase)seamCaptureBase(remove);seamChoiceIndex=0;seamRankChoices();seamDrawChoices();seamShowChoice();
}
function seamFillThreshold(){return Math.max(12,+$('seamStrength').value)}
function seamPick(p,remove){
 const m=seamGeometry(),point=p.map(v=>v*seamScale);seamClearChoices();seamCaptureBase(remove);seamAssistPoints=[p];
 const barriers=seamBarrier(),occupied=typeof selectionOccupied==='function'?selectionOccupied():null,scope=typeof selectionScope==='function'?selectionScope():null,threshold=seamFillThreshold();
 let flood=SeamGeometry.regions(m,point,threshold,{barriers,occupied,scope});
 const tiny=Math.max(80,m.w*m.h*.008);
 if(!flood.length||Math.max(...flood.map(f=>f.area))<tiny)flood=SeamGeometry.regions(m,point,Math.max(threshold*2,28),{barriers,occupied,scope});
 for(const f of flood)seamPushChoice({...f,kind:f.kind||('裁边 '+f.threshold)},point);
 for(const bias of [.015,.03]){
  const found=SeamGeometry.radial(m,point,{bias,barriers,occupied,scope});if(!found)continue;
  seamPushChoice(Object.assign(seamContourChoice([found.path],'连续边线'+(bias===.03?' · 较紧':' · 较宽'))||{},{support:found.support}),point);
 }
 if(!seamChoices.length){const axis=SeamGeometry.axisPoints(m,point,{barriers,occupied,scope});if(axis)for(const variant of SeamGeometry.strokeContours(m,axis,{barriers,occupied,scope}))seamPushChoice(seamContourChoice(variant.paths,'长轴扩展'),point)}
 if(seamChoices.length)seamBeginChoices(remove);else if(remove&&seamRemoveIsland(p))return;else{$('seamInfo').textContent='裁边未闭合。可沿衣片内部划线、补缝，或点「模型辅助」。';status('当前选区未改动。请点在衣片内部，或沿同一片划线')}
}
function seamRemoveIsland(point){
 const part=typeof selectedComponent==='function'?selectedComponent(point):null;
 if(!part||part.area<=0||part.area>=part.total)return false;
 checkpoint();rangeInvalidateChoices();const pixels=mc.getImageData(0,0,mask.width,mask.height),clip=typeof recognitionRange!=='undefined'&&recognitionRange?rangeBinary(mask.width,mask.height):null;
 for(let i=0;i<part.mask.length;i++)if((!clip||clip[i])&&part.mask[i])pixels.data[i*4+3]=0;
 mc.putImageData(pixels,0,0);const binary=new Uint8Array(part.mask.length);for(let i=0;i<binary.length;i++)binary[i]=pixels.data[i*4+3]>127?1:0;
 poly=[];paths=SeamGeometry.contours(binary,mask.width,mask.height,+$('smooth').value);activeNode=null;positive=[];negative=[];resetCorrections();render();status('已去除点中的独立选区；其他选区保留');return true;
}
function seamPaintChoice(result){
 const m=seamGeometry(),c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d'),d=x.createImageData(m.w,m.h);
 for(let i=0;i<result.mask.length;i++)if(result.mask[i])d.data.set([97,102,230,255],i*4);x.putImageData(d,0,0);
 mc.clearRect(0,0,mask.width,mask.height);mc.drawImage(seamChoiceBase,0,0);seamApply(c,seamChoiceRemove,null,false);
}
function seamShowChoice(){
 if(!seamChoices.length||!seamChoiceBase)return;const result=seamChoices[seamChoiceIndex];
 if(!seamChoiceRecorded){checkpoint();seamChoiceRecorded=true}
 seamPaintChoice(result);
 $('seamCandidate').disabled=seamChoices.length<2;$('seamCandidate').textContent='接缝候选 '+(seamChoiceIndex+1)+' / '+seamChoices.length+' · 点击切换';$('seamInfo').textContent=(result.kind||'闭合区域')+'；只改本次点选，已有部位不会被模型覆盖。';status('已'+(seamChoiceRemove?'去除':'追加')+'裁边区域 · 右侧可换候选，下一块可继续点选');
 [...seamChoiceGallery.children].forEach((button,index)=>button.classList.toggle('active',index===seamChoiceIndex));
}
async function seamModelAssist(){
 if(!image||busy)return status('请等待当前操作完成');
 if(!seamAssistPoints?.length)return status('请先在要选的衣片上点击或划线，再使用模型辅助');
 const id=++seamAssistId,remove=seamChoiceRemove,had=seamChoices.length,before=seamChoiceBase?seamChoiceBase.toDataURL():maskURL();
 const sampled=seamAssistPoints.length<=12?seamAssistPoints:Array.from({length:12},(_,i)=>seamAssistPoints[Math.round(i*(seamAssistPoints.length-1)/11)]);
 status('正在补充模型候选；完成后需点缩略图才会改选区');
 try{
  const d=await(await api('/api/stroke',{image:imageURL,mask:before,mode:remove?'remove':'keep',points:sampled,foreground:editingBackground?null:foregroundURL(),negative:[],box:regionBox,smooth:+$('smooth').value})).json();
  if(id!==seamAssistId)return;
  const m=seamGeometry(),base=document.createElement('canvas');base.width=m.w;base.height=m.h;const bx=base.getContext('2d',{willReadFrequently:true});bx.drawImage(seamChoiceBase,0,0,m.w,m.h);const previous=bx.getImageData(0,0,m.w,m.h).data;
  for(const option of (d.candidates?.length?d.candidates:[d])){
   const img=await bitmap(option.mask);if(id!==seamAssistId)return;
   const tiny=document.createElement('canvas');tiny.width=m.w;tiny.height=m.h;const x=tiny.getContext('2d',{willReadFrequently:true});x.drawImage(img,0,0,m.w,m.h);
   const pixels=x.getImageData(0,0,m.w,m.h).data,binary=new Uint8Array(m.w*m.h);let area=0;
   for(let i=0;i<binary.length;i++){const now=pixels[i*4]>127,was=previous[i*4+3]>127;binary[i]=remove?was&&!now:now&&!was;if(binary[i])area++}
   if(area<Math.max(12,m.w*m.h*.0002)||area>m.w*m.h*.55)continue;
   seamPushChoice({mask:binary,area,kind:option.name||'模型辅助'},sampled[0].map(v=>v*seamScale));
  }
  if(!seamChoices.length)return status('模型没有可用增量区域；当前选区保持不变，可用补缝或描边');
  seamRankChoices();seamDrawChoices();
  if(!had)seamBeginChoices(remove);
  else status('已加入模型候选 · 点右侧缩略图才会替换本次选区，已完成的部位不会被覆盖');
 }catch(error){if(id!==seamAssistId)return;status('模型辅助未完成：'+error.message+'。当前选区未改动')}
}
function seamUseChoice(index){if(!seamChoices.length)return;seamChoiceTouched=true;seamChoiceIndex=index;seamChoiceRecorded=false;seamShowChoice()}
$('seamCandidate').onclick=()=>{if(!seamChoices.length)return;seamUseChoice((seamChoiceIndex+1)%seamChoices.length)};
const seamAssistButton=document.createElement('button');seamAssistButton.id='seamModelAssist';seamAssistButton.textContent='模型辅助';seamAssistButton.title='当前部署未包含模型';seamAssistButton.hidden=true;$('seamCandidate').after(seamAssistButton);seamAssistButton.onclick=seamModelAssist;
const seamCandidateUpdate=updateCandidate;updateCandidate=function(){seamCandidateUpdate();if(seamChoices.length){$('previewCandidate').disabled=seamChoices.length<2;$('previewCandidate').textContent='接缝候选 '+(seamChoiceIndex+1)+' / '+seamChoices.length}};
const seamPreviewCandidate=$('previewCandidate').onclick;$('previewCandidate').onclick=()=>seamChoices.length?$('seamCandidate').click():seamPreviewCandidate();
$('seamUndoGuide').onclick=()=>{seamGuides.pop();seamClearChoices();$('seamUndoGuide').disabled=!seamGuides.length;render();status('已撤销最近补缝，请重新点选区域')};
function seamFinish(straight=false){
 if((seamDraftMode||tool)==='seamGuide'){
  const line=seamDraft();if(line.length<2)return status('请点击断缝两端，至少两个定位点，Enter 保存分隔线');seamGuides.push(line);seamReset();seamClearChoices();$('seamUndoGuide').disabled=false;document.querySelector('[data-tool=seamPoint]').click();render();status('已补接缝分隔线 · 现在点击旁边部位内部，沿边线选出整块');return;
 }
 const points=seamDraft();if(points.length<3||seamSegments.length<2)return status('请沿部位边线至少选择三个不同的拐点');
 const close=seamTrace(points.at(-1),points[0],straight===true);const path=[...points,...close.slice(1,-1)];
 let area=0;path.forEach((a,i)=>{const b=path[(i+1)%path.length];area+=a[0]*b[1]-a[1]*b[0]});if(Math.abs(area)<4)return status('描边面积过小，请增加不同方向的定位点');
 const c=document.createElement('canvas');c.width=mask.width;c.height=mask.height;const x=c.getContext('2d');x.fillStyle='#6166e6';x.beginPath();drawPath(x,path);x.fill();const empty=!currentPixels().data.some((v,i)=>i%4===3&&v);
 seamResumeTool='seamPen';seamApply(c,false,empty?path:null);seamReset();document.querySelector('[data-tool=seamPen]').click();render();$('seamInfo').textContent='路径已闭合，可拖动锚点调整，或继续描下一块。';status('已生成可编辑直线锚点 · 可用钢笔修边，完成切片后继续下一块');
}
function seamBack(){if(seamSegments.length){const removed=seamSegments.pop();if(!seamSegments.length)seamAnchor=removed[0];seamHover=null;$('seamInfo').textContent=(seamSegments.length+1)+' 个定位点 · 可继续落点或取消';render();status('已撤销上一段接缝描边')}else if(seamAnchor){seamReset();render()}else $('undo').click()}
function seamCancel(){seamReset();render();status('已取消未闭合描边，已选区域保留')}
$('seamFinish').onclick=e=>seamFinish(e.altKey);$('seamBack').onclick=seamBack;$('seamCancel').onclick=seamCancel;$('seamStrength').oninput=()=>{$('seamStrengthValue').value=$('seamStrength').value};
seamPanel.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>{tool=b.dataset.tool;$('seamFinish').textContent=tool==='seamGuide'?'保存接缝分隔线 / Enter':'闭合当前裁片 / Enter';document.querySelectorAll('[data-tool]').forEach(x=>x.classList.toggle('active',x===b));render();status(tool==='seamGuide'?'点击断缝两端，可增加中间拐点；Enter 保存开放分隔线，然后点选部位':tool==='seamPen'?'在拼接线拐点点击；自动吸附，Alt 点击直线，点首点或 Enter 闭合':'在闭合部位内部点击；边线弱时补缝或切换磁性钢笔')});
const seamRender=render;render=function(){seamRender();if(!image)return;if(seamTools.includes(tool)&&!$('preview').checked){ctx.save();ctx.strokeStyle='#db7840';ctx.lineWidth=2/zoom;ctx.setLineDash([5/zoom,3/zoom]);for(const line of seamGuides){ctx.beginPath();line.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.stroke()}ctx.restore()}if(!['seamPen','seamGuide'].includes(tool)&&!seamAnchor)return;const points=seamDraft();if(!points.length&&seamAnchor)points.push(seamAnchor);ctx.save();ctx.strokeStyle='#13a9ed';ctx.fillStyle='#fff';ctx.lineWidth=2/zoom;ctx.lineJoin='round';ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.stroke();if(seamHover&&points.length){ctx.setLineDash([5/zoom,3/zoom]);ctx.beginPath();ctx.moveTo(...points.at(-1));seamHover.slice(1).forEach(p=>ctx.lineTo(...p));ctx.stroke();ctx.setLineDash([])}for(const p of points){ctx.beginPath();ctx.arc(...p,2.5/zoom,0,Math.PI*2);ctx.fill();ctx.stroke()}if(points.length){ctx.fillStyle='#21ba75';ctx.beginPath();ctx.arc(...points[0],5/zoom,0,Math.PI*2);ctx.fill()}ctx.restore()};
const seamDown=canvas.onpointerdown,seamMove=canvas.onpointermove,seamUp=canvas.onpointerup;
canvas.onpointerdown=e=>{if(!seamTools.includes(tool)||space)return seamDown(e);if(!image||busy||e.button!==0)return;e.preventDefault();const p=pos(e);if(!['seamPen','seamGuide'].includes(tool)){seamPick(p,tool==='seamRemove');return}const points=seamDraft();if(tool==='seamPen'&&points.length&&seamSegments.length>=2&&Math.hypot(p[0]-points[0][0],p[1]-points[0][1])<10/zoom)return seamFinish(e.altKey);if(!seamAnchor){seamAnchor=p;seamDraftMode=tool;render();return}const from=points.length?points.at(-1):seamAnchor;if(Math.hypot(from[0]-p[0],from[1]-p[1])<2/zoom)return;seamSegments.push(seamTrace(from,p,e.altKey));seamHover=null;render();$('seamInfo').textContent=(seamSegments.length+1)+(tool==='seamGuide'?' 个定位点 · Enter 保存分隔线':' 个定位点 · 点绿色首点或按 Enter 闭合');};
canvas.onpointermove=e=>{if(!seamTools.includes(tool)||drag?.pan)return seamMove(e);if(['seamPen','seamGuide'].includes(tool)&&seamAnchor&&performance.now()-seamLastMove>80){seamLastMove=performance.now();const points=seamDraft();seamHover=seamTrace(points.length?points.at(-1):seamAnchor,pos(e),e.altKey);render()}};
canvas.onpointerup=e=>{if(!seamTools.includes(tool)||drag?.pan)return seamUp(e)};
const seamKeys=document.onkeydown;document.onkeydown=e=>{if(!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)&&['seamPen','seamGuide'].includes(tool)&&(seamAnchor||seamSegments.length)){if(e.key==='Escape'){e.preventDefault();return seamCancel()}if(e.key==='Enter'){e.preventDefault();return seamFinish(e.altKey)}if(e.key==='Backspace'||e.key==='Delete'||((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z')){e.preventDefault();return seamBack()}}return seamKeys(e)};
const seamUndo=$('undo').onclick;$('undo').onclick=()=>{seamAssistId++;if(['seamPen','seamGuide'].includes(tool)&&seamAnchor)return seamBack();return seamUndo()};
for(const id of ['clear','newSelection']){const handler=$(id).onclick;$(id).onclick=()=>{seamReset();seamClearChoices();return handler()}}
const seamLoad=loadImage;loadImage=async function(url){seamReset();seamClearChoices();seamResumeTool=null;seamGuides=[];$('seamUndoGuide').disabled=true;seamMap=null;seamImage=null;return seamLoad(url)};
const seamCommit=commit;commit=async function(){if(seamAnchor)return status('请先闭合或取消当前接缝描边，再完成切片');const mode=seamTools.includes(tool)?tool:seamResumeTool,count=pieces.length,previous=selected;await seamCommit();if(seamTools.includes(mode)&&(pieces.length>count||previous>=0&&selected<0)){pieces[previous>=0?previous:pieces.length-1].frontendSeamTool=mode;document.querySelector('[data-tool='+mode+']').click();status('已完成 '+pieces.length+' 块裁片 · 继续用接缝裁剪制作下一块')}};$('commit').onclick=commit;

// A candidate belongs to one mask revision; manual edits must not be overwritten.
document.addEventListener('click',e=>{if(e.target.closest('[data-tool],#commit,#undo,#clear,#newSelection,#pieces'))seamClearChoices()},true);
document.addEventListener('click',e=>{const button=e.target.closest('[data-tool]');if(button){const mode=button.dataset.tool;if(seamTools.includes(mode))seamResumeTool=mode;else if(['point','negative'].includes(mode))seamResumeTool=null}if(e.target.closest('#wholeGarment,#refineSelection,#recognize,#findPatternRegion,#patternGrid'))seamResumeTool=null},true);
const seamModeList=list;list=function(){seamModeList();[...$('pieces').children].forEach((row,i)=>{const handler=row.onclick;row.onclick=async()=>{const canceled=!!seamAnchor;seamReset();await handler();seamResumeTool=seamTools.includes(pieces[i]?.frontendSeamTool)?pieces[i].frontendSeamTool:null;if(seamResumeTool)document.querySelector('[data-tool=node]').click();if(canceled)status('已切换到保存的裁片；上一片未闭合描边已取消')}})};
const seamDownload=download;download=function(blob,name){
 if(name.endsWith('.json')&&blob.type==='application/json'){
  const state={guides:structuredClone(seamGuides),segments:structuredClone(seamSegments),anchor:seamAnchor?.slice()||null,draftMode:seamDraftMode,mode:tool,resumeTool:seamResumeTool,selected,strength:+$('seamStrength').value};
  return blob.text().then(text=>{const data=JSON.parse(text);data.frontendSeams=state;return seamDownload(new Blob([JSON.stringify(data)],{type:'application/json'}),name)}).catch(e=>{status('接缝工程保存失败：'+e.message);throw e});
 }else return seamDownload(blob,name);
};
const seamProjectLoad=$('projectFile').onchange;$('projectFile').onchange=async e=>{
 try{const file=e.target.files[0];if(!file)return;const data=JSON.parse(await file.text());await seamProjectLoad(e);const state=data.frontendSeams;if(!state)return;
  const lines=value=>Array.isArray(value)&&value.length<=500&&value.every(line=>Array.isArray(line)&&line.length<=10000&&line.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)));
  if(!lines(state.guides)||!lines(state.segments))throw Error('接缝工程定位点格式不正确');
  seamGuides=state.guides;seamSegments=state.segments;seamAnchor=Array.isArray(state.anchor)&&state.anchor.length===2&&state.anchor.every(Number.isFinite)?state.anchor:null;seamDraftMode=seamAnchor?(state.draftMode==='seamGuide'||state.mode==='seamGuide'?'seamGuide':'seamPen'):null;$('seamUndoGuide').disabled=!seamGuides.length;
  if(Number.isFinite(state.strength))$('seamStrength').value=state.strength;$('seamStrengthValue').value=$('seamStrength').value;
  seamResumeTool=seamTools.includes(state.resumeTool)?state.resumeTool:seamTools.includes(state.mode)?state.mode:null;
  if(seamTools.includes(state.mode))document.querySelector('[data-tool='+state.mode+']').click();else if(['point','negative','box','node','deleteNode','hand','polygon','add','erase'].includes(state.mode))document.querySelector('[data-tool='+state.mode+']').click();else if(seamResumeTool)document.querySelector('[data-tool='+seamResumeTool+']').click();
  if(Number.isInteger(state.selected)&&state.selected>=0&&state.selected<pieces.length)selected=state.selected;list();render();status('工程已恢复，包含接缝补线及未闭合描边');
 }catch(error){status(error.message)}
};

// Interior strokes guide several edge searches; the line itself is never painted
// into the selection. Multiple local contours represent bent / long garment parts.
let seamActiveStroke=null;
function seamPickStroke(points,remove){
 const m=seamGeometry(),mapPoints=points.map(p=>p.map(v=>v*seamScale));seamClearChoices();seamCaptureBase(remove);seamAssistPoints=points;
 const barriers=seamBarrier(),occupied=typeof selectionOccupied==='function'?selectionOccupied():null,scope=typeof selectionScope==='function'?selectionScope():null;
 for(const f of SeamGeometry.strokeRegions(m,mapPoints,seamFillThreshold(),{barriers,occupied,scope}))seamPushChoice(f,mapPoints[Math.floor(mapPoints.length/2)]);
 if(!seamChoices.length)for(const variant of SeamGeometry.strokeContours(m,mapPoints,{barriers}))seamPushChoice(seamContourChoice(variant.paths,'沿线轮廓'),mapPoints[0]);
 // ponytail: conservative rejection of ragged/porous floods, not a semantic
 // guarantee that an accepted shape corresponds to a specific garment part.
 if(seamChoices.length&&!seamChoices.some(c=>c.compact>=.08)){
  seamClearChoices();render();$('seamInfo').textContent='未找到可靠的闭合接缝，选区未改动。可用描边在接缝拐点落点后按 Enter 闭合。';
  return status('接缝识别不可靠，已保留原选区；请沿实际接缝定位，避免误选帽子或袖子');
 }
 if(seamChoices.length){seamBeginChoices(remove);status('已按裁边线扩展划过的衣片 · 模型不会自动改写')}
 else if(remove&&seamRemoveIsland(points[0]))return;
 else{$('seamInfo').textContent='沿线未找到闭合裁边。可补缝、改划在同一片内部，或点「模型辅助」。';status('当前选区未改动')}
}
const seamStrokeRender=render;render=function(){seamStrokeRender();if(!seamActiveStroke)return;ctx.save();ctx.strokeStyle=seamActiveStroke.remove?'#df6571':'#18b583';ctx.lineWidth=6/zoom;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();seamActiveStroke.points.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.stroke();ctx.restore()};
const seamInteriorDown=canvas.onpointerdown,seamInteriorMove=canvas.onpointermove,seamInteriorUp=canvas.onpointerup,seamInteriorCancel=canvas.onpointercancel;
canvas.onpointerdown=e=>{if(image&&!busy&&!space&&e.button===0&&['seamPoint','seamRemove'].includes(tool)){e.preventDefault();canvas.setPointerCapture(e.pointerId);seamActiveStroke={remove:tool==='seamRemove',points:[pos(e)]};render();return}return seamInteriorDown(e)};
canvas.onpointermove=e=>{if(!seamActiveStroke)return seamInteriorMove(e);const p=pos(e),last=seamActiveStroke.points.at(-1);if(Math.hypot(p[0]-last[0],p[1]-last[1])*zoom>=4){seamActiveStroke.points.push(p);render()}};
canvas.onpointerup=async e=>{
 if(!seamActiveStroke)return seamInteriorUp(e);const stroke=seamActiveStroke;seamActiveStroke=null;const end=pos(e);stroke.points.push(end);let length=0;for(let i=1;i<stroke.points.length;i++)length+=Math.hypot(stroke.points[i][0]-stroke.points[i-1][0],stroke.points[i][1]-stroke.points[i-1][1]);
 if(typeof jointEnabled!=='undefined'&&jointEnabled){await jointRecognize(length*zoom<6?[stroke.points[0]]:stroke.points,stroke.remove);return}
 if(length*zoom<6)seamPick(stroke.points[0],stroke.remove);else seamPickStroke(stroke.points,stroke.remove);render();
};
canvas.onpointercancel=e=>{seamActiveStroke=null;render();return seamInteriorCancel(e)};
window.addEventListener('blur',()=>{if(seamActiveStroke){seamActiveStroke=null;render()}});
const seamResetBeforeStroke=seamReset;seamReset=function(){seamActiveStroke=null;seamResetBeforeStroke()};
document.querySelector('[data-tool=seamPoint]').textContent='◉ 接缝保留（点选／划线）';document.querySelector('[data-tool=seamRemove]').textContent='⊖ 接缝去除（点选／划线）';
document.querySelector('[data-tool=seamPoint]').title='单击或沿衣片内部划线，按可见拼缝选出整块';document.querySelector('[data-tool=seamRemove]').title='点在要去掉的部位上，沿拼缝减去这一整片；可先点整件再逐片去除';
seamPanel.querySelector('.note').prepend('长片或弯曲部位可沿内部划线，松开后自动向边线扩展；一条线只经过同一片。');
const seamStrokeKeys=document.onkeydown;document.onkeydown=e=>{if(seamActiveStroke&&e.key==='Escape'){e.preventDefault();seamActiveStroke=null;render();return status('已取消本次内部划线，当前选区保留')}return seamStrokeKeys(e)};

const seamLineButton=document.createElement('button');seamLineButton.id='seamLinearize';seamLineButton.disabled=true;seamLineButton.textContent='直线贴缝（可撤销）';seamLineButton.title='让当前边界的较长直线段贴近附近图像边线，完成后可拖动锚点修边；已有曲线手柄原样保留';$('seamFinish').before(seamLineButton);
seamLineButton.onclick=()=>{
 if(!image||busy||seamAnchor||seamActiveStroke||!paths.length)return status('请先完成当前选区，再进行直线贴缝');
 const m=seamGeometry(),working=paths.map(c=>c.map(p=>p.map(v=>v*seamScale))),result=SeamGeometry.linearize(m,working,{barriers:seamBarrier()}),updated=paths.map((c,i)=>c.some(p=>p.length!==2)?structuredClone(c):result[i].map(p=>p.map(v=>v/seamScale)));
 let changed=0;updated.forEach((c,i)=>c.forEach((p,j)=>{if(Math.hypot(p[0]-paths[i][j][0],p[1]-paths[i][j][1])>.05)changed++}));
 if(!changed)return status('当前直线段没有更合适的附近边线；保留现有路径与曲线手柄');
 checkpoint();seamClearChoices();paths=updated;activeNode=null;rasterPaths();document.querySelector('[data-tool=node]').click();status('已微调 '+changed+' 个直线锚点 · 请放大检查，可拖点修边或 Ctrl Z 撤销');
};
const seamLineRender=render;render=function(){seamLineRender();seamLineButton.disabled=!image||busy||!paths.length||!!seamAnchor||!!seamActiveStroke};

// The user chose sparse seam corners as the primary workflow; old SAM tools remain
// explicit alternatives, and a saved project's explicit mode still takes priority.
const seamPenKeys=document.onkeydown;document.onkeydown=e=>{
 if(!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)&&seamAnchor){if(e.key==='Escape'){e.preventDefault();return seamCancel()}if(e.key==='Enter'){e.preventDefault();return seamFinish(e.altKey)}}
 if(!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&(seamTools.includes(tool)||seamResumeTool)){
  const key=e.key.toLowerCase();if(key==='p'||key==='a'){e.preventDefault();if(key==='a'&&seamAnchor)return status('请先 Enter 闭合描边，再按 A 调整锚点；Esc 可取消当前描边');document.querySelector('[data-tool='+(key==='p'?'seamPen':'node')+']').click();return}
 }
 return seamPenKeys(e);
};
const seamPenButton=document.querySelector('[data-tool=seamPen]');seamPenButton.textContent='⌁ 磁性钢笔 · 接缝拐点 P';seamPenButton.title='沿拼接线点击少量拐点，Enter闭合；Alt点击或Alt Enter直线连接，A切换修边';seamPanel.querySelector('h3').after(seamPenButton);
const seamNodeButton=document.querySelector('[data-tool=node]');seamNodeButton.textContent='⌘ 调整锚点 A';seamPenButton.after(seamNodeButton);const seamQuickNote=seamPanel.querySelector('.note');seamQuickNote.textContent='沿每块拼接边点少量拐点，Enter 闭合；Alt 点击或 Alt Enter 直线连接。A 调整锚点，P 继续描片；Ctrl Z 撤销，Esc 取消。';seamNodeButton.after(seamQuickNote);
const seamPsdRegions=showPsdRegions;showPsdRegions=function(){seamPsdRegions();document.querySelector('[data-tool=seamPoint]').click()};
if(!image){document.querySelector('[data-tool=seamPoint]').click();status('请上传图片 · 点击或沿衣片内部划线选出整块');$('empty').querySelector('p').textContent='上传图片 → 点击或沿线划过衣片 → 检查预览 → 完成切片'}



