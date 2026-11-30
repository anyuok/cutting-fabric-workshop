let trainingTimer=null;
const exportModel=document.createElement('button');exportModel.textContent='导出当前候选模型';
const importModel=document.createElement('label');importModel.className='button';importModel.textContent='导入模型包';
const modelFile=document.createElement('input');modelFile.type='file';modelFile.accept='.zip';modelFile.hidden=true;importModel.append(modelFile);
$('revertTraining').after(exportModel,importModel);
const importPSDs=document.createElement('label');importPSDs.className='button';importPSDs.textContent='从多个 PSD 收集待检查样本';
const psdFiles=document.createElement('input');psdFiles.type='file';psdFiles.accept='.psd';psdFiles.multiple=true;psdFiles.hidden=true;importPSDs.append(psdFiles);
const psdImportStatus=document.createElement('p');psdImportStatus.className='note';psdImportStatus.textContent='选择自己的 PSD，提取原图和部位边界；逐个确认后才进入训练。';
importModel.after(importPSDs,psdImportStatus);
psdFiles.onchange=async()=>{const files=[...psdFiles.files];if(!files.length)return;if(files.length>30){psdImportStatus.textContent='每次最多选择30个 PSD';psdFiles.value='';return}try{psdFiles.disabled=true;psdImportStatus.textContent='正在提取 PSD 边界，请稍候…';const data=new FormData();for(const file of files)data.append('files',file);const response=await fetch('/api/samples/import-psd',{method:'POST',body:data});const result=await response.json();if(!response.ok)throw Error(result.error);psdImportStatus.textContent=result.results.map(r=>`${r.name}：${r.error||`新增 ${r.added} 个待检查样本，跳过 ${r.skipped} 个重复部位`}`).join('；');await refreshSamples();await refreshTraining()}catch(e){psdImportStatus.textContent=e.message}finally{psdFiles.disabled=false;psdFiles.value=''}};
exportModel.onclick=async()=>{try{exportModel.disabled=true;const r=await fetch('/api/training/export');if(!r.ok)throw Error((await r.json()).error);const url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download='garment-model.zip';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000)}catch(e){status(e.message)}finally{await refreshTraining()}};
modelFile.onchange=async()=>{const file=modelFile.files[0];if(!file)return;try{modelFile.disabled=true;const data=new FormData();data.append('file',file);const r=await fetch('/api/training/import',{method:'POST',body:data});if(!r.ok)throw Error((await r.json()).error);await refreshTraining();status('模型已导入，尚未启用。验证指标来自导出电脑，请先检查。')}catch(e){status(e.message)}finally{modelFile.value='';modelFile.disabled=false}};
async function refreshTraining(){
 const r=await fetch('/api/training');if(!r.ok)throw Error('无法读取训练状态');const d=await r.json(),j=d.job,check=d.readiness,running=['running','starting'].includes(j.status);
 $('trainingState').textContent=`当前模型：${d.active?'本地微调 '+d.active.slice(0,8):'原始 SAM2'}。已确认 ${check.confirmed} 个样本 / ${check.sources} 张原图；训练 ${check.train_sources} 张，验证 ${check.validation_sources} 张。\n${check.errors.join('；')||'数据检查通过；仍需检查部位标签和边界质量'}\n${j.stage||j.status}${j.total?' '+j.step+'/'+j.total:''}${j.error?'：'+j.error:''}`;
 $('trainingMetrics').textContent=j.candidate_iou==null?'':`验证 IoU：基础 ${j.baseline_iou.toFixed(4)} → 候选 ${j.candidate_iou.toFixed(4)}。${j.note}`;
 if(j.gate){const reasons=j.gate.reasons||[],regressions=j.gate.regressions||[];$('trainingMetrics').textContent+='\n'+(reasons.length?'未通过：'+reasons.join('；'):'逐部位检查通过，仍需检查新图效果');if(regressions.length)$('trainingMetrics').textContent+='\n退步案例（最多显示20条）：'+regressions.slice(0,20).map(r=>`${r.part}/${r.prompt} ${r.baseline.toFixed(3)}→${r.candidate.toFixed(3)}`).join('；')}
 $('trainingLog').textContent=j.log||'尚无训练日志';$('startTraining').disabled=running||!check.ready;$('smokeTraining').disabled=running||!check.environment||!check.confirmed;$('stopTraining').disabled=!running;$('activateTraining').disabled=running||!j.eligible||j.smoke;$('revertTraining').disabled=!d.active;
 exportModel.disabled=running||j.status!=='completed';modelFile.disabled=running;
 if(j.imported)$('trainingState').textContent+='\n导入模型：验证指标来自导出电脑，未在本机复测。';
 clearTimeout(trainingTimer);if(running&&$('sampleDialog').open)trainingTimer=setTimeout(()=>refreshTraining().catch(e=>status(e.message)),1500);
}
async function trainingAction(path,data={}){try{await api('/api/training/'+path,data);await refreshTraining()}catch(e){status(e.message);$('trainingState').textContent=e.message}}
const trainingLibrary=$('sampleLibrary').onclick;$('sampleLibrary').onclick=async()=>{await trainingLibrary();await refreshTraining()};
$('refreshTraining').onclick=()=>refreshTraining().catch(e=>status(e.message));
$('startTraining').onclick=()=>trainingAction('start',{epochs:+$('trainingEpochs').value});
$('smokeTraining').onclick=()=>trainingAction('start',{smoke:true});
$('stopTraining').onclick=()=>trainingAction('stop');
$('activateTraining').onclick=()=>trainingAction('activate');
$('revertTraining').onclick=()=>trainingAction('revert');
$('sampleDialog').addEventListener('close',()=>clearTimeout(trainingTimer));
