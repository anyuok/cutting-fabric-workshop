/* Shared feedback for existing workbench operations; inference and geometry stay unchanged. */
(function(){
 const active=new Map(),previousInert=new Map(),overlay=$('foregroundLoading'),card=overlay.querySelector('.loadingCard');
 const titleNode=card.querySelector('strong');titleNode.id='operationTitle';
 const phaseNode=document.createElement('span');phaseNode.id='operationPhase';titleNode.after(phaseNode);
 const progress=document.createElement('progress');progress.id='operationProgress';progress.max=100;phaseNode.after(progress);
 const hint=card.querySelector('small'),baseStatus=status,nativeFetch=window.fetch.bind(window);
 const notice=document.createElement('section');notice.id='appErrorNotice';notice.hidden=true;notice.setAttribute('role','alert');notice.setAttribute('aria-live','assertive');
 notice.innerHTML='<div class="feedbackErrorHead"><strong id="feedbackErrorTitle"></strong><button id="feedbackErrorDismiss" type="button" aria-label="关闭错误提示">关闭 ×</button></div><p id="feedbackErrorMessage"></p><details id="feedbackErrorDetailBox"><summary>错误详情</summary><pre id="feedbackErrorDetails"></pre></details>';
 document.body.append(notice);$('feedbackErrorDismiss').onclick=()=>notice.hidden=true;
 let sequence=0,ticker=null,started=0,phase='',legacy=null,errorSerial=0,lastError='';
 const rootTask=()=>[...active.values()].find(x=>x.kind==='operation')||active.values().next().value;
 function hideError(){notice.hidden=true;lastError='';notice.classList.remove('inDialog');document.body.append(notice)}
 function refresh(){
  const task=rootTask();if(!task)return;
  titleNode.textContent='正在'+task.title+'…';phaseNode.textContent=phase||'请稍候，完成后会自动恢复操作';
  const elapsed=Math.floor((performance.now()-started)/1000);$('foregroundElapsed').textContent='已用时 '+elapsed+' 秒';
  hint.textContent=elapsed>=15?'仍在处理，请勿重复提交；失败时会显示具体提示。':'处理期间请稍候，完成后会自动恢复操作。';
  const fraction=phase.match(/(\d+)\s*\/\s*(\d+)/),percent=phase.match(/(\d+)%/);
  if(fraction&&+fraction[2]>0)progress.value=Math.min(100,+fraction[1]/+fraction[2]*100);
  else if(percent)progress.value=Math.min(100,+percent[1]);else progress.removeAttribute('value');
 }
 function placeOverlay(){
  const dialog=[...document.querySelectorAll('dialog[open]')].pop();overlay.classList.toggle('inDialogLoading',!!dialog);
  if(dialog){const head=dialog.querySelector('.previewHead');if(head)head.after(overlay);else dialog.prepend(overlay)}else $('stage').append(overlay);
 }
 function begin(title,kind='request'){
  if(!active.size){hideError();started=performance.now();phase='';
   for(const selector of ['header','#toolRail','#contextToolbar','#piecePanel']){const element=document.querySelector(selector);if(element){previousInert.set(element,element.inert);element.inert=true}}
   placeOverlay();overlay.hidden=false;$('stage').setAttribute('aria-busy','true');ticker=setInterval(refresh,250);
  }
  const id=++sequence;active.set(id,{title,kind});refresh();return id;
 }
 function finish(id){
  active.delete(id);if(active.size)return refresh();
  clearInterval(ticker);ticker=null;overlay.hidden=true;overlay.classList.remove('inDialogLoading');$('stage').append(overlay);$('stage').setAttribute('aria-busy','false');
  for(const [element,inert] of previousInert)element.inert=inert;previousInert.clear();
 }
 function showFailure(cause,title,warning=false){
  if(cause?.name==='AbortError')return cause;if(cause?.feedbackShown)return cause;
  const raw=String(cause?.details||cause?.message||cause||'未知错误');let message=String(cause?.message||cause||'处理失败，请重试');
  if(/allocate|out of memory|内存不足|内存分配/i.test(raw))message='内存不足，处理未完成。请关闭其他占用内存的程序，或使用更小的文件后重试。';
  else if(cause?.name==='SyntaxError'&&/JSON|unexpected/i.test(raw)||/unexpected token|not valid JSON|JSON.parse|in JSON at position/i.test(raw))message='文件或服务返回的数据格式有误，请检查后重试。';
  else if(cause?.name==='TimeoutError')message='等待服务响应超时。服务可能仍在处理，请稍后再试。';
  else if(/failed to fetch|networkerror|network request|connection.*(lost|failed)|load failed/i.test(raw))message='服务连接失败，请确认服务已启动、网络正常后重试。';
  else if(/winerror 5|permission denied|access is denied|拒绝访问/i.test(raw))message='无法访问或写入文件，请检查文件与保存目录权限后重试。';
  const error=new Error(message);error.name=cause?.name||'Error';error.details=raw;error.feedbackShown=true;
  if(!notice.hidden&&(raw===lastError||message===$('feedbackErrorMessage').textContent))return error;
  lastError=raw;errorSerial++;
  const dialog=[...document.querySelectorAll('dialog[open]')].pop();notice.classList.toggle('inDialog',!!dialog);(dialog||document.body).prepend(notice);
  notice.classList.toggle('warning',warning);$('feedbackErrorTitle').textContent=warning?'操作提示':(title||rootTask()?.title||'操作')+'失败';
  $('feedbackErrorMessage').textContent=message;$('feedbackErrorDetails').textContent=raw.slice(0,1200);$('feedbackErrorDetailBox').hidden=raw===message;
  $('feedbackErrorDetailBox').open=false;notice.hidden=false;baseStatus(message);return error;
 }
 status=function(text){
  text=String(text);baseStatus(text);
  if(active.size){phase=text;refresh()}
  if(/^(请先|请上传|请选择|请输入|没有可导出|未发现可用|PSD 文件请)/.test(text))showFailure(new Error(text),'',true);
  else if(/失败|出错|异常|无法|内存不足|超时|未应用[:：]|未完成[:：]|unexpected|cannot read|not defined|decode|SyntaxError/i.test(text))showFailure(new Error(text));
 };
 async function run(title,task){
  if(active.size){baseStatus('正在处理，请稍候再操作');return}
  const token=begin(title,'operation'),serial=errorSerial,initial=$('status').textContent;
  try{
   await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
   const result=await task();if(serial===errorSerial&&$('status').textContent===initial)baseStatus(title+'已完成');return result;
  }catch(error){showFailure(error,title)}finally{finish(token)}
 }
 // Legacy nested matting calls share a lease; the outer upload keeps its own lease.
 clearInterval(foregroundTimer);foregroundTimer=null;
 setForegroundLoading=function(enabled){if(enabled){if(legacy===null)legacy=begin('处理图片','legacy')}else if(legacy!==null){finish(legacy);legacy=null}};
 function requestTitle(path){
  for(const [prefix,title] of [['/api/ai-cutline','AI 外线'],['/api/psd/import','PSD 单件裁片'],['/api/pieces/export','打包导出裁片'],['/api/psd','导出 PSD'],['/api/uploads','上传图片'],['/api/foreground','去除背景'],['/api/semantic/candidates','识别裁片候选'],['/api/refine','精修裁片'],['/api/segment','识别裁片'],['/api/stroke','识别选区'],['/api/paths','生成钢笔路径'],['/api/patterns','处理参考裁片'],['/api/training','提交训练任务'],['/api/samples','处理样本']])if(path.startsWith(prefix))return title;
  return '处理请求';
 }
 window.fetch=async function(input,options={}){
  const path=new URL(typeof input==='string'?input:input.url,location.href).pathname;
  const method=(options.method||input?.method||'GET').toUpperCase();
  const readingProjectImage=method==='GET'&&active.size&&/^\/api\/uploads\/[^/]+\/image$/.test(path);
  if(!path.startsWith('/api/')||method==='GET'&&!readingProjectImage||method==='HEAD'||path==='/api/semantic/cancel')return nativeFetch(input,options);
  const label=requestTitle(path),token=begin(label),errorTitle=rootTask()?.kind==='operation'?rootTask().title:label,controller=new AbortController(),signal=options.signal||input?.signal;
  let timedOut=false,done=false,reading=false;
  const abort=()=>controller.abort();if(signal?.aborted)abort();else signal?.addEventListener('abort',abort,{once:true});
  const waitMs=path==='/api/psd'||path==='/api/psd/import'?600000:300000;
  const deadline=setTimeout(()=>{timedOut=true;controller.abort()},waitMs);
  const end=()=>{if(done)return;done=true;clearTimeout(deadline);signal?.removeEventListener('abort',abort);finish(token)};
  const failure=error=>{
   if(timedOut){const timeout=new Error('请求等待超时');timeout.name='TimeoutError';return showFailure(timeout,errorTitle)}
   if(error?.name==='AbortError')return error;
   return showFailure(error,errorTitle);
  };
  try{
   const response=await nativeFetch(input,{...options,signal:controller.signal});
   if(!response.ok){
    const text=await response.text();let message='请求失败（HTTP '+response.status+'），请稍后重试';
    try{const data=JSON.parse(text);if(data.error)message=typeof data.error==='string'?data.error:JSON.stringify(data.error)}catch{}
    const error=new Error(message);error.details=text||message;throw error;
   }
   for(const method of ['json','blob']){const read=response[method].bind(response);response[method]=async()=>{
    reading=true;try{return await read()}catch(error){
     if(method==='json'&&error.name==='SyntaxError'){const invalid=new Error('服务返回的数据格式有误，请重试');invalid.details=error.message;throw failure(invalid)}throw failure(error);
    }finally{end()}
   }}
   // Some successful chunk/delete requests intentionally do not consume a body.
   setTimeout(()=>{if(!reading)end()},0);return response;
  }catch(error){end();throw failure(error)}
 };
 function wrap(id,event,title){
  const element=$(id),handler=element?.[event];if(typeof handler!=='function')return;
  element[event]=function(e){
   if(event==='onchange'&&this.type==='file'&&!this.files.length)return handler.call(this,e);
   if(event==='onclick'&&['save','psd','commit','downloadCutout','editBackground','refineSelection','recognize','vector'].includes(id)&&!image){showFailure(new Error('请先上传图片或 PSD 后再操作'),title,true);return}
   return run(title,async()=>{try{return await handler.call(this,e)}finally{if(event==='onchange'&&this.type==='file')this.value=''}});
  };
 }
 for(const [id,title] of [['file','上传图片'],['psdRegionsFile','PSD 单件裁片'],['projectFile','打开工程'],['patternFiles','上传参考裁片']])wrap(id,'onchange',title);
 for(const [id,title] of [['psd','导出 PSD'],['batchExport','打包导出裁片'],['save','保存工程'],['commit','保存裁片'],['downloadCutout','导出去背景图片'],['editBackground','修正背景'],['refineSelection','精修裁片'],['recognize','识别裁片'],['vector','生成钢笔路径']])wrap(id,'onclick',title);
 const exportPiece=downloadPiece;downloadPiece=piece=>run('导出裁片图片',()=>exportPiece(piece));
 function blockWhileWorking(event){
  if(event.type==='click'&&!event.isTrusted)return;
  if(!active.size||event.target.closest('#appErrorNotice'))return;
  const button=event.target.closest('button');if(button&&/^(close|semanticClose|stopTraining)/i.test(button.id))return;
  event.preventDefault();event.stopImmediatePropagation();
 }
 document.addEventListener('pointerdown',blockWhileWorking,true);document.addEventListener('click',blockWhileWorking,true);
 document.addEventListener('close',()=>{if(active.size)placeOverlay()},true);
 document.addEventListener('keydown',event=>{
  if(!active.size||event.target.closest('#appErrorNotice')||event.key==='Escape'&&document.querySelector('dialog[open]'))return;
  event.preventDefault();event.stopImmediatePropagation();
 },true);
 window.addEventListener('unhandledrejection',event=>{if(event.reason?.name!=='AbortError')showFailure(event.reason)});
 window.addEventListener('error',event=>{if(event.error)showFailure(event.error)});
})();
