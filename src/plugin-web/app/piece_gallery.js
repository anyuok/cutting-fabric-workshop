// Thumbnails use an isolated canvas: no selection tint, handles, or other pieces.
const galleryList=list;
const pieceThumbCache=new WeakMap();let galleryQueue=Promise.resolve();
list=function(){
 galleryList();[...$('pieces').children].forEach((row,i)=>{
  const piece=pieces[i],number=document.createElement('span');number.className='pieceNumber';number.textContent=i+1;
  const thumb=document.createElement('canvas');thumb.className='pieceThumbnail';thumb.width=thumb.height=56;thumb.setAttribute('aria-label',piece.name+' 裁片预览');
  row.prepend(number,thumb);
  row.querySelectorAll('button')[0].classList.add('pieceRemove');row.querySelectorAll('button')[1].classList.add('pieceDownload');row.lastElementChild.classList.add('pieceCode');
  const original=image,paint=async()=>{
   if(!row.isConnected||image!==original)return;
   const cacheKey=piece.mask||piece.overlay||piece.paths;
   const cached=pieceThumbCache.get(piece);if(cached?.mask===cacheKey&&cached.image===original){thumb.getContext('2d').putImageData(cached.pixels,0,0);return}
   // Build a probe-sized alpha mask. Lazy PSD import may only have a tiny purple overlay;
   // always sample the alpha channel (or re-rasterize paths) instead of RGB.
   const probe=document.createElement('canvas');const factor=192/Math.max(original.width,original.height);probe.width=Math.max(1,Math.round(original.width*factor));probe.height=Math.max(1,Math.round(original.height*factor));
   const x=probe.getContext('2d');
   if(piece.mask){x.drawImage(await bitmap(piece.mask),0,0,probe.width,probe.height)}
   else if(piece.paths&&typeof drawPath==='function'){x.clearRect(0,0,probe.width,probe.height);x.save();x.scale(probe.width/original.width,probe.height/original.height);x.fillStyle='#fff';x.beginPath();for(const curve of piece.paths)drawPath(x,curve);x.fill('evenodd');x.restore()}
   else if(piece.overlay){x.clearRect(0,0,probe.width,probe.height);x.drawImage(piece.overlay,0,0,probe.width,probe.height)}
   else if(typeof ensurePieceMask==='function'){await ensurePieceMask(piece);x.drawImage(await bitmap(piece.mask),0,0,probe.width,probe.height)}
   else return;
   if(!row.isConnected||image!==original)return;
   const d=x.getImageData(0,0,probe.width,probe.height).data;
   let left=probe.width,top=probe.height,right=0,bottom=0;
   // Prefer alpha; fall back to luma only when the source is an opaque L/RGB mask (R channel).
   for(let y=0;y<probe.height;y++)for(let px=0;px<probe.width;px++){const i=(y*probe.width+px)*4;const a=d[i+3];const cover=a>0?a:d[i];if(cover>10){left=Math.min(left,px);top=Math.min(top,y);right=Math.max(right,px+1);bottom=Math.max(bottom,y+1)}}
   if(right<=left||bottom<=top)return;
   const sx=left/probe.width*original.width,sy=top/probe.height*original.height,sw=(right-left)/probe.width*original.width,sh=(bottom-top)/probe.height*original.height;
   const scale=Math.min(52/sw,52/sh),w=sw*scale,h=sh*scale,dx=(56-w)/2,dy=(56-h)/2,c=thumb.getContext('2d');
   c.clearRect(0,0,56,56);c.drawImage(original,sx,sy,sw,sh,dx,dy,w,h);c.globalCompositeOperation='destination-in';
   const a=document.createElement('canvas');a.width=a.height=56;const ax=a.getContext('2d');ax.drawImage(probe,left,top,right-left,bottom-top,dx,dy,w,h);let pixels=ax.getImageData(0,0,56,56);for(let j=0;j<pixels.data.length;j+=4){const alpha=pixels.data[j+3]>0?pixels.data[j+3]:pixels.data[j];pixels.data[j]=pixels.data[j+1]=pixels.data[j+2]=255;pixels.data[j+3]=alpha}ax.putImageData(pixels,0,0);c.drawImage(a,0,0);c.globalCompositeOperation='source-over';pieceThumbCache.set(piece,{mask:cacheKey,image:original,pixels:c.getImageData(0,0,56,56)});
  };galleryQueue=galleryQueue.then(paint).catch(()=>{thumb.title='预览生成失败，可点击裁片重新查看'});
 });
};

// Keep saved projects portable, even though editing requests reuse a local file URL.
const galleryDownload=download;
download=function(blob,name){
 if(name.endsWith('.json')&&blob.type==='application/json'){
  return (async()=>{const data=JSON.parse(await blob.text());if(data.image?.startsWith('/api/uploads/')){const r=await fetch(data.image);if(!r.ok)throw Error('无法读取工程原图');const raw=await r.blob();data.image=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(raw)})}return galleryDownload(new Blob([JSON.stringify(data)],{type:'application/json'}),name)})().catch(e=>{status('保存失败：'+e.message);throw e});
 }else return galleryDownload(blob,name);
};

$('file').onchange=async e=>{
 const file=e.target.files[0];if(!file||busy)return;
 if(/\.psd$/i.test(file.name)){status('PSD 文件请使用顶部“PSD 一键裁片”');e.target.value='';return}
 busy=true;setForegroundLoading(true);
 try{
  const begin=await(await api('/api/uploads',{size:file.size})).json();const chunkSize=4*1024*1024;
  for(let offset=0;offset<file.size;offset+=chunkSize){
   status('上传图片 '+Math.floor(offset/file.size*100)+'%');$('foregroundElapsed').textContent='正在分块上传 '+Math.floor(offset/file.size*100)+'%';
   const r=await fetch('/api/uploads/'+begin.id+'/chunk?offset='+offset,{method:'POST',body:file.slice(offset,offset+chunkSize)});if(!r.ok)throw Error((await r.json()).error||'图片上传失败');
  }
  const result=await(await api('/api/uploads/'+begin.id+'/finish',{})).json();await loadImage(result.image);$('project').value=file.name.replace(/\.[^.]+$/,'');
 }catch(err){status('上传失败：'+err.message)}finally{busy=false;setForegroundLoading(false);e.target.value=''}
};
