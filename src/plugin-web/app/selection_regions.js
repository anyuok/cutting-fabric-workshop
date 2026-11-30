/* Selection edits reuse the actual mask; independent islands need no new estimate. */
function selectedComponent(point){const data=currentPixels().data,binary=new Uint8Array(mask.width*mask.height);for(let i=0;i<binary.length;i++)binary[i]=data[i*4+3]>127?1:0;return SeamGeometry.component(binary,mask.width,mask.height,point)}
const regionPick=seamPick;seamPick=function(point,remove){
 if(seamKeepOnly&&!remove){const part=selectedComponent(point);if(part.area>0&&part.area<part.total){
  checkpoint();rangeInvalidateChoices();const pixels=mc.getImageData(0,0,mask.width,mask.height),scope=recognitionRange?rangeBinary(mask.width,mask.height):null;
  for(let i=0;i<part.mask.length;i++)if((!scope||scope[i])&&!part.mask[i])pixels.data[i*4+3]=0;
  mc.putImageData(pixels,0,0);const binary=new Uint8Array(part.mask.length);for(let i=0;i<binary.length;i++)binary[i]=pixels.data[i*4+3]>127?1:0;
  poly=[];paths=SeamGeometry.contours(binary,mask.width,mask.height,+$('smooth').value);activeNode=null;positive=[];negative=[];resetCorrections();render();return status('仅保留点中的独立选区；可撤销或继续追加');
 }}return regionPick(point,remove);
};
let regionForeground=null,regionForegroundMap=null;
function selectionForeground(){
 if(!foreground||editingBackground)return null;const m=seamGeometry();if(regionForeground===foreground&&regionForegroundMap?.length===m.w*m.h)return regionForegroundMap;
 const c=document.createElement('canvas');c.width=m.w;c.height=m.h;const x=c.getContext('2d');x.drawImage(foreground,0,0,c.width,c.height);const data=x.getImageData(0,0,c.width,c.height).data,binary=new Uint8Array(m.w*m.h);for(let i=0;i<binary.length;i++)binary[i]=data[i*4]>80?1:0;regionForeground=foreground;return regionForegroundMap=binary;
}
function selectionMask(minAlpha=40){
 const m=seamGeometry(),c=document.createElement('canvas');c.width=m.w;c.height=m.h;
 const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(mask,0,0,m.w,m.h);const data=x.getImageData(0,0,m.w,m.h).data,raw=new Uint8Array(m.w*m.h);let n=0;
 for(let i=0;i<raw.length;i++)if(data[i*4+3]>minAlpha){raw[i]=1;n++}
 return n?raw:null;
}
function selectionOccupied(){
 if(seamChoiceRemove||seamKeepOnly)return null;const raw=selectionMask();if(!raw)return null;
 const m=seamGeometry(),out=new Uint8Array(raw.length);
 for(let y=0;y<m.h;y++)for(let x0=0;x0<m.w;x0++){if(!raw[y*m.w+x0])continue;for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){const xx=x0+dx,yy=y+dy;if(xx>=0&&yy>=0&&xx<m.w&&yy<m.h)out[yy*m.w+xx]=1}}
 return out;
}
function selectionScope(){
 if(!seamChoiceRemove)return null;
 return selectionMask()||selectionForeground();
}
const regionBarrier=seamBarrier;seamBarrier=function(){
 const barrier=regionBarrier(),allowed=selectionForeground(),len=(allowed||barrier||[]).length||seamGeometry().w*seamGeometry().h;
 if(!allowed)return barrier;const result=barrier?Uint8Array.from(barrier):new Uint8Array(len);
 if(allowed)for(let i=0;i<len;i++)if(!allowed[i])result[i]=1;
 return result;
};
const regionShow=seamShowChoice;seamShowChoice=function(){const allowed=selectionForeground(),choice=seamChoices[seamChoiceIndex];if(allowed&&choice)for(let i=0;i<allowed.length;i++)choice.mask[i]&=allowed[i];return regionShow()};
