(function(){
 const button=$('aiCutline'),aiInput=$('aiCutlineAi'),psdInput=$('aiCutlinePsd');
 const psdInputLabel=$('psdRegionsFile').closest('label');psdInputLabel.after(button,aiInput,psdInput);
 // 无模型首版：入口保持 hidden；二期恢复时改回 button.hidden=false
 button.hidden=true;button.title='当前部署入口已临时屏蔽，二期恢复';
 let aiFile=null;
 button.onclick=()=>{if(busy)return status('正在处理，请稍候');aiFile=null;aiInput.value='';psdInput.value='';aiInput.click()};
 aiInput.onchange=()=>{aiFile=aiInput.files[0]||null;if(aiFile)psdInput.click()};
 psdInput.onchange=async()=>{
  const psdFile=psdInput.files[0];if(!aiFile||!psdFile)return;busy=true;
  try{
   status('正在把已验证的 AI 外裁剪线写入 PSD…');
   const form=new FormData();form.append('ai',aiFile);form.append('psd',psdFile);
   const response=await fetch('/api/ai-cutline/export',{method:'POST',body:form});
   download(await response.blob(),psdFile.name.replace(/\.psd$/i,'')+'-ai-cutline.psd');status('AI 外线 PSD 已导出');
  }catch(error){status(error.message)}finally{busy=false;aiFile=null;aiInput.value='';psdInput.value=''}
 };
})();
