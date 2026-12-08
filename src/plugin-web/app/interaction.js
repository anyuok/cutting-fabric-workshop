// Polygon controls and size-correct brush cursor.
async function undoPolygonPoint(){if(!poly.length)return status('没有待撤销的圈选点');poly.pop();render();status('已撤销一个圈选点，剩余 '+poly.length+' 点；可继续撤销或添加点')}
function cancelPolygon(){poly=[];while(history.length&&history[history.length-1].polygonStep)history.pop();render();status('已取消本次多边形，原有选区保留')}
const pointUndo=$('undo').onclick;$('undo').onclick=async()=>{if(poly.length)return undoPolygonPoint();return pointUndo()};$('undoPolygonPoint').onclick=undoPolygonPoint;$('cancelPolygon').onclick=cancelPolygon;
const polygonKeys=document.onkeydown;document.onkeydown=e=>{if(!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)){if(e.key==='Escape'&&(poly.length||tool==='polygon')){e.preventDefault();cancelPolygon();return}if(poly.length&&(['Backspace','Delete'].includes(e.key)||((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'))){e.preventDefault();undoPolygonPoint();return}}return polygonKeys(e)};
let brushPointer=null;
function syncSpaceHandRail(){const shown=space?'hand':tool;document.querySelectorAll('[data-tool]').forEach(x=>x.classList.toggle('active',x.dataset.tool===shown))}
function updateBrushCursor(){
 const panning=!!drag?.pan,handMode=space||tool==='hand';
 const active=image&&brushPointer&&['add','erase','point','negative'].includes(tool)&&!(['point','negative'].includes(tool)&&importedPsd&&$('psdPointMode').checked)&&!handMode&&!panning;
 const cursor=$('brushCursor');cursor.hidden=!active;
 const next=active?'none':panning?'grabbing':handMode?'grab':'crosshair';
 canvas.style.cursor=next;$('stage').style.cursor=handMode||panning?next:'';
 syncSpaceHandRail();
 if(!active)return;const r=$('stage').getBoundingClientRect(),diameter=+$('brush').value*zoom;cursor.style.width=diameter+'px';cursor.style.height=diameter+'px';cursor.style.left=brushPointer.x-r.left+'px';cursor.style.top=brushPointer.y-r.top+'px'
}
$('stage').addEventListener('pointermove',e=>{brushPointer=e.target===canvas?{x:e.clientX,y:e.clientY}:null;updateBrushCursor()});$('stage').addEventListener('pointerleave',()=>{brushPointer=null;updateBrushCursor()});$('brush').addEventListener('input',updateBrushCursor);window.addEventListener('keydown',updateBrushCursor);window.addEventListener('keyup',updateBrushCursor);const cursorRender=render;render=function(){cursorRender();updateBrushCursor()};

// Known PSD boundaries are user supplied, never a preloaded style or a SAM guess.
let importedPsd=null;
const importedLoadImage=loadImage;loadImage=async function(url){importedPsd=null;$('psdRegionPanel').hidden=true;await importedLoadImage(url)};
function showPsdRegions(){const list=$('psdRegionList');list.replaceChildren();const blank=document.createElement('option');blank.value='';blank.text='选择 PSD 裁片';list.append(blank);for(const r of importedPsd.regions){const option=document.createElement('option');option.value=r.id;option.text=r.name;list.append(option)}$('psdRegionPanel').hidden=false;$('psdPointMode').checked=true}
async function selectPsdRegion(region,mode='keep'){
 if(busy)return;
 const keys=new Set(paths.map(c=>JSON.stringify(c)));
 const complete=region.paths.every(c=>keys.has(JSON.stringify(c)));
 if(mode==='keep'&&complete)return status('该裁片已选中；钢笔曲线保持不变');
 checkpoint();busy=true;
 try{
  const before=mc.getImageData(0,0,mask.width,mask.height).data;let hadSelection=false;
  for(let i=3;i<before.length;i+=4)if(before[i]){hadSelection=true;break}
  const previousPaths=structuredClone(paths);
  regionBox=null;poly=[];positive=[];negative=[];candidates=[];candidateIndex=0;selected=-1;chosenPattern=null;
  const area=document.createElement('canvas');area.width=mask.width;area.height=mask.height;const x=area.getContext('2d');x.fillStyle='#6166e6';x.beginPath();for(const curve of region.paths)drawPath(x,curve);x.fill('evenodd');
  mc.globalCompositeOperation=mode==='remove'?'destination-out':'source-over';mc.drawImage(area,0,0);mc.globalCompositeOperation='source-over';
  paths=[];resetCorrections();render();
  if(!hadSelection&&mode==='keep')paths=structuredClone(region.paths);
  else if(mode==='remove'&&complete){const removed=new Set(region.paths.map(c=>JSON.stringify(c)));paths=previousPaths.filter(c=>!removed.has(JSON.stringify(c)))}
  else if(mode==='keep'&&previousPaths.length){const pixels=x.getImageData(0,0,mask.width,mask.height).data;let overlap=false;for(let i=3;i<pixels.length;i+=4)if(pixels[i]&&before[i]){overlap=true;break}paths=overlap?(await(await api('/api/paths',{mask:maskURL(),smooth:+$('smooth').value})).json()).paths:previousPaths.concat(structuredClone(region.paths))}
  else {const d=await(await api('/api/paths',{mask:maskURL(),smooth:+$('smooth').value})).json();paths=d.paths}
  $('name').value=nextName(hadSelection?'组合裁片':region.name);$('code').value=hadSelection?'':region.id;$('psdRegionList').value=region.id;updateCandidate();render();
  status((mode==='remove'?'已从选区去除':'已追加选中')+' PSD 裁片“'+region.name+'”；继续点击可组合其他部位，撤销可恢复上一步');
 }catch(e){status('部位选区已保留，边界生成失败：'+e.message)}finally{busy=false}
}
function rasterizePathsMaskDataURL(curves,width,height){
 const area=document.createElement('canvas');area.width=width;area.height=height;
 const x=area.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,width,height);x.fillStyle='#fff';x.beginPath();
 for(const curve of curves)drawPath(x,curve);x.fill('evenodd');
 return area.toDataURL();
}
async function ensurePieceMask(piece){
 if(piece.mask)return piece.mask;
 if(!piece.paths||!piece.paths.length||!image)throw Error('裁片缺少路径，无法生成蒙版');
 piece.mask=rasterizePathsMaskDataURL(piece.paths,image.width,image.height);
 return piece.mask;
}
async function completeImportedPsd(){
 // Perf (Change B): skip N× full-size mask toDataURL during import. Workbench becomes
 // editable with paths + tiny overlays; full masks materialize lazily on edit/PNG/save.
 const tiny=document.createElement('canvas');
 const factor=Math.min(1,512/Math.max(image.width,image.height));tiny.width=Math.max(1,Math.round(image.width*factor));tiny.height=Math.max(1,Math.round(image.height*factor));
 const names=new Set(),done=[];
 const tx=tiny.getContext('2d');
 for(const region of importedPsd.regions){
  status('正在完成裁片 '+(done.length+1)+' / '+importedPsd.regions.length+'…');
  tx.clearRect(0,0,tiny.width,tiny.height);tx.save();tx.scale(tiny.width/image.width,tiny.height/image.height);tx.fillStyle='#6166e6';tx.beginPath();for(const curve of region.paths)drawPath(tx,curve);tx.fill('evenodd');tx.restore();
  let name=region.name||'裁片',number=2;while(names.has(name))name=(region.name||'裁片')+' '+number++;names.add(name);
  done.push({name,code:region.id,psdRegionId:region.id,sourceLayerIndex:region.layer_index,mask:null,paths:structuredClone(region.paths),visible:true,overlay:await bitmap(tiny.toDataURL())});
 }
 pieces=done;selected=-1;paths=[];positive=[];negative=[];history=[];mc.clearRect(0,0,mask.width,mask.height);list();render();
}
const importedOutlineRender=render;render=function(){
 importedOutlineRender();if(!image||!importedPsd?.autoCompleted||$('preview').checked)return;
 ctx.save();ctx.strokeStyle='#217654';ctx.lineWidth=1.2/zoom;
 pieces.forEach((piece,index)=>{if(index===selected||!piece.visible)return;for(const curve of piece.paths||[]){ctx.beginPath();drawPath(ctx,curve);ctx.stroke()}});ctx.restore();
};
async function importPsdFile(file){
 if(!file||busy)return;busy=true;
 try{
  status('正在读取 PSD 图层并生成裁片钢笔路径…');
  const form=new FormData();form.append('file',file);
  const response=await fetch('/api/psd/import',{method:'POST',body:form});
  const d=await response.json();if(!response.ok)throw Error(d.error||'PSD 导入失败');
  await loadImage(d.image);importedPsd={name:file.name,regions:d.regions,sourceId:d.source_id,originalSize:d.original_size,autoCompleted:true};showPsdRegions();busy=true;await completeImportedPsd();
  $('project').value=file.name.replace(/\.psd$/i,'');
  status((d.resized?'原图 '+d.original_size.join('×')+'，工作尺寸 '+d.width+'×'+d.height+'（预览用工作尺寸，PSD 保留原尺寸导出）；':'')+
   '已自动完成 '+pieces.length+' 块裁片'+(d.notch_count?'，已保留 '+d.notch_count+' 处灰线封口缺口':'')+'，可直接导出 PSD；点击列表或裁片可修边，无需逐块完成。'+
   (d.warnings||[]).join('；')+(d.regions.length?'':'未发现可用边界；当前自动描边适用于透明背景、独立图层的浅色纸样。'));
 }catch(e){status(e.message)}finally{busy=false}
}
$('psdRegionsFile').onchange=async e=>{try{await importPsdFile(e.target.files[0])}finally{e.target.value=''}};
$('psdRegionList').onchange=()=>{const r=importedPsd?.regions.find(r=>r.id===$('psdRegionList').value);if(!r)return;if(importedPsd.autoCompleted){const index=pieces.findIndex(p=>p.psdRegionId===r.id);if(index>=0){$('pieces').children[index].click();document.querySelector('[data-tool=node]').click()}else status('该裁片已移除，重新上传可恢复')}else selectPsdRegion(r)};
// Known imported boundaries take priority over all model and seam handlers.
canvas.addEventListener('pointerdown',e=>{
 if(!importedPsd||!$('psdPointMode').checked||!['point','negative','seamPoint','seamRemove'].includes(tool)||space||e.button!==0)return;
 e.preventDefault();e.stopImmediatePropagation();if(busy)return;
 const p=pos(e),hit=importedPsd.regions.filter(r=>{const shape=new Path2D();for(const curve of r.paths)drawPath(shape,curve);return ctx.isPointInPath(shape,p[0],p[1],'evenodd')}).sort((a,b)=>a.area_hint-b.area_hint)[0];
 if(hit&&importedPsd.autoCompleted){
  const index=pieces.findIndex(piece=>piece.psdRegionId===hit.id);
  if(index<0)return status('该裁片已从完成列表移除；重新上传可恢复全部结果');
  if(['negative','seamRemove'].includes(tool)){pieces.splice(index,1);selected=-1;paths=[];mc.clearRect(0,0,mask.width,mask.height);list();render();status('已移除裁片；导出时该源图层将隐藏')}else{
   $('pieces').children[index].click();document.querySelector('[data-tool=node]').click();status('已打开完成的裁片，拖动锚点/手柄修边，保存后可直接导出');
  }
 }
 else if(hit)selectPsdRegion(hit,['negative','seamRemove'].includes(tool)?'remove':'keep');
 else status('该位置没有 PSD 裁片边界；可按名称选择小部位，或关闭 PSD 点选后使用模型');
},true);
const psdProjectDownload=download;download=function(blob,name){if(importedPsd&&name.endsWith('.json')&&blob.type==='application/json'){const metadata=structuredClone(importedPsd);return blob.text().then(text=>{const d=JSON.parse(text);d.psdRegions=metadata;return psdProjectDownload(new Blob([JSON.stringify(d)],{type:'application/json'}),name)})}else return psdProjectDownload(blob,name)};
const psdProjectLoad=$('projectFile').onchange;$('projectFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;const d=JSON.parse(await f.text());await psdProjectLoad(e);if(d.psdRegions){importedPsd=d.psdRegions;showPsdRegions()}};
