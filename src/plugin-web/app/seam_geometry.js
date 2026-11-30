/* Image-only seam geometry. No model, server request, or supplied part outlines. */
(function(root){
'use strict';
function boxBlur(src,w,h,rx,ry){
 const stride=w+1,integral=new Float64Array((h+1)*stride),out=new Float32Array(src.length);
 for(let y=0;y<h;y++){let run=0;for(let x=0;x<w;x++){run+=src[y*w+x];integral[(y+1)*stride+x+1]=integral[y*stride+x+1]+run}}
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const a=Math.max(0,x-rx),b=Math.min(w,x+rx+1),c=Math.max(0,y-ry),d=Math.min(h,y+ry+1);out[y*w+x]=(integral[d*stride+b]-integral[c*stride+b]-integral[d*stride+a]+integral[c*stride+a])/((b-a)*(d-c))}
 return out;
}
function gradX(src,w,h){const o=new Float32Array(src.length);for(let y=0;y<h;y++)for(let x=1;x<w-1;x++)o[y*w+x]=Math.abs(src[y*w+x+1]-src[y*w+x-1]);return o}
function gradY(src,w,h){const o=new Float32Array(src.length);for(let y=1;y<h-1;y++)for(let x=0;x<w;x++)o[y*w+x]=Math.abs(src[y*w+x+w]-src[y*w+x-w]);return o}
function sampleF(src,w,h,x,y){
 if(x<1||y<1||x>=w-1||y>=h-1)return 0;const xx=Math.floor(x),yy=Math.floor(y),fx=x-xx,fy=y-yy,i=yy*w+xx;
 return src[i]*(1-fx)*(1-fy)+src[i+1]*fx*(1-fy)+src[i+w]*(1-fx)*fy+src[i+w+1]*fx*fy;
}
function studioFlood(w,h,gray,bump,tex){
 if(!gray)return null;
 let texAll=0;if(tex)for(let i=0;i<tex.length;i++)if(tex[i]>8)texAll++;
 function swallowed(out){
  if(!tex||texAll<w*h*.02)return false;let t=0;for(let i=0;i<out.length;i++)if(tex[i]>8&&out[i])t++;
  return t>texAll*.35;
 }
 function paint(out,start,gStep,eLim,tLim,absLim){
  const q=new Int32Array(w*h);let head=0,tail=0,bg=gray[start];
  const ok=(from,to)=>Math.abs(gray[to]-gray[from])<gStep&&Math.abs(gray[to]-bg)<absLim&&(!bump||bump[to]<eLim)&&(!tex||tex[to]<tLim);
  if(!ok(start,start)||out[start])return 0;
  out[start]=1;q[tail++]=start;
  while(head<tail){
   const i=q[head++],x=i%w,y=(i-x)/w;
   for(const j of [x?i-1:-1,x<w-1?i+1:-1,y?i-w:-1,y<h-1?i+w:-1]){
    if(j<0||out[j]||!ok(i,j))continue;out[j]=1;q[tail++]=j;
   }
  }
  return tail;
 }
 function run(gStep,eLim,tLim,absLim){
  const out=new Uint8Array(w*h);let n=0;
  for(const start of [2,w-3,(h-3)*w+2,(h-3)*w+(w-3)])n+=paint(out,start,gStep,eLim,tLim,absLim);
  return {out,n};
 }
 let found=run(8,10,6,24);
 if(swallowed(found.out))found=run(6,8,4,18);
 if(found.n<w*h*.004||found.n>w*h*.88||swallowed(found.out))return null;
 if(tex){
  const r=Math.max(6,Math.round(Math.min(w,h)/70)),backup=Uint8Array.from(found.out);
  let fabric=new Uint8Array(w*h);
  for(let i=0;i<tex.length;i++)if(tex[i]>7)fabric[i]=1;
  fabric=binaryWindow(binaryWindow(fabric,w,h,r,false),w,h,r,true);
  fillBinaryHoles(fabric,w,h);
  for(let i=0;i<found.out.length;i++)if(found.out[i]&&fabric[i])found.out[i]=0;
  let left=0;for(let i=0;i<found.out.length;i++)if(found.out[i])left++;
  if(left<w*h*.004)for(let i=0;i<found.out.length;i++)found.out[i]=backup[i];
 }
 const dil=binaryWindow(found.out,w,h,2,false);
 if(tex)for(let i=0;i<dil.length;i++)if(dil[i]&&!found.out[i]&&tex[i]>7)dil[i]=0;
 return dil;
}
function studioFromCorners(map){
 if(map.studio)return map.studio;
 return studioFlood(map.w,map.h,map.gray,map.edge,map.tex);
}
function growStudio(on,w,h,gray,tex,bump){
 const q=new Int32Array(w*h),seed=new Float32Array(w*h),seen=new Uint8Array(w*h);let head=0,tail=0;
 for(let i=0;i<on.length;i++)if(!on[i]){q[tail++]=i;seen[i]=1;seed[i]=gray[i]}
 if(!tail)return;
 while(head<tail){
  const i=q[head++],x=i%w,g0=gray[i],sg=seed[i];
  const tLim=sg>200?2.2:4.8,absLim=sg>200?14:44,gStep=sg>200?8:13;
  for(const j of [x?i-1:-1,x<w-1?i+1:-1,i>=w?i-w:-1,i<w*(h-1)?i+w:-1]){
   if(j<0||seen[j]||!on[j])continue;
   if(tex&&tex[j]>=tLim)continue;
   if(bump&&bump[j]>=12)continue;
   if(Math.abs(gray[j]-g0)>=gStep||Math.abs(gray[j]-sg)>=absLim)continue;
   on[j]=0;seen[j]=1;seed[j]=sg;q[tail++]=j;
  }
 }
}
function fillBinaryHoles(on,w,h){
 const seen=new Uint8Array(on.length),q=new Int32Array(on.length);let head=0,tail=0;
 function push(i){if(i<0||i>=on.length||on[i]||seen[i])return;seen[i]=1;q[tail++]=i}
 push(0);push(w-1);push((h-1)*w);push((h-1)*w+w-1);
 for(let x=0;x<w;x++){push(x);push((h-1)*w+x)}
 for(let y=0;y<h;y++){push(y*w);push(y*w+w-1)}
 while(head<tail){
  const i=q[head++],x=i%w;
  if(x)push(i-1);if(x<w-1)push(i+1);if(i>=w)push(i-w);if(i<w*(h-1))push(i+w);
 }
 for(let i=0;i<on.length;i++)if(!on[i]&&!seen[i])on[i]=1;
}
function chamfer(on,w,h){
 const d=new Float32Array(on.length),inf=w+h;
 for(let i=0;i<on.length;i++)d[i]=on[i]?inf:0;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const i=y*w+x;if(!d[i])continue;let m=d[i];
  if(x)m=Math.min(m,d[i-1]+1);if(y)m=Math.min(m,d[i-w]+1);
  if(x&&y)m=Math.min(m,d[i-w-1]+1.4);if(x<w-1&&y)m=Math.min(m,d[i-w+1]+1.4);
  d[i]=m;
 }
 for(let y=h-1;y>=0;y--)for(let x=w-1;x>=0;x--){
  const i=y*w+x;if(!d[i])continue;let m=d[i];
  if(x<w-1)m=Math.min(m,d[i+1]+1);if(y<h-1)m=Math.min(m,d[i+w]+1);
  if(x<w-1&&y<h-1)m=Math.min(m,d[i+w+1]+1.4);if(x&&y<h-1)m=Math.min(m,d[i+w-1]+1.4);
  d[i]=m;
 }
 return d;
}
function build(rgba,w,h){
 const gray=new Float32Array(w*h),red=new Float32Array(w*h),blue=new Float32Array(w*h),edge=new Float32Array(w*h),line=new Float32Array(w*h),fold=new Float32Array(w*h);
 for(let i=0;i<gray.length;i++){gray[i]=.299*rgba[i*4]+.587*rgba[i*4+1]+.114*rgba[i*4+2];red[i]=rgba[i*4]-rgba[i*4+1];blue[i]=rgba[i*4+2]-rgba[i*4+1]}
 const radius=Math.max(4,Math.round(Math.min(w,h)/70)),spacing=Math.max(5,Math.round(Math.min(w,h)/90));
 const local=boxBlur(gray,w,h,1,1),coarse=boxBlur(gray,w,h,radius,radius);
 const fineX=gradX(local,w,h),fineY=gradY(local,w,h),texX=boxBlur(fineX,w,h,radius,1),texY=boxBlur(fineY,w,h,1,radius);
 const chromaR=boxBlur(red,w,h,radius,radius),chromaB=boxBlur(blue,w,h,radius,radius);
 const bg=(gray[2]+gray[w-3]+gray[(h-3)*w+2]+gray[(h-3)*w+(w-3)])/4;
 const tex=new Float32Array(w*h);for(let i=0;i<tex.length;i++)tex[i]=texX[i]+texY[i];
 const shade=boxBlur(gray,w,h,Math.max(18,Math.round(Math.min(w,h)/4.5)),Math.max(18,Math.round(Math.min(w,h)/4.5)));
 const band=new Float32Array(w*h);for(let i=0;i<band.length;i++)band[i]=coarse[i]-shade[i];
 const bump=new Float32Array(w*h);
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
  const i=y*w+x;
  bump[i]=Math.max(Math.max(0,fineX[i]-texX[i]),Math.max(0,fineY[i]-texY[i]),Math.hypot(chromaR[i+1]-chromaR[i-1],chromaB[i+1]-chromaB[i-1]));
 }
 let studio=studioFlood(w,h,coarse,bump,tex);
 const on=new Uint8Array(w*h);
 if(studio){for(let i=0;i<on.length;i++)if(!studio[i])on[i]=1;growStudio(on,w,h,coarse,tex,bump);fillBinaryHoles(on,w,h);for(let i=0;i<on.length;i++)studio[i]=on[i]?0:1}
 else{
  for(let i=0;i<on.length;i++)if(Math.abs(gray[i]-bg)>18||tex[i]>7)on[i]=1;
  let filled=0;for(let i=0;i<on.length;i++)if(on[i])filled++;
  if(filled<w*h*.15)for(let i=0;i<on.length;i++)on[i]=1;
 }
 const dist=chamfer(on,w,h);
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
  const i=y*w+x,c=local[i];
  const vx=Math.max(0,local[i-1]-c)+Math.max(0,local[i+1]-c),vy=Math.max(0,local[i-w]-c)+Math.max(0,local[i+w]-c);
  const vd=Math.max(0,local[i-w-1]-c)+Math.max(0,local[i+w+1]-c),ve=Math.max(0,local[i-w+1]-c)+Math.max(0,local[i+w-1]-c);
  const valley=Math.max(vx,vy,vd*.92,ve*.92);if(valley<4)continue;
  const gxp=local[i+1]-local[i-1],gyp=local[i+w]-local[i-w],len=Math.hypot(gxp,gyp)||1;
  const a=sampleF(local,w,h,x+gxp/len*spacing,y+gyp/len*spacing),b=sampleF(local,w,h,x-gxp/len*spacing,y-gyp/len*spacing);
  if(Math.min(a,b)<c+8&&valley<26)continue;
  if(valley<52){
   const period=Math.max(3,Math.min(8,Math.round(spacing/2))),nx=gxp/len,ny=gyp/len;let parallel=0,neighbor=0;
   for(const s of [-2,-1,1,2]){
    const fx=sampleF(fineX,w,h,x+nx*period*s,y+ny*period*s),fy=sampleF(fineY,w,h,x+nx*period*s,y+ny*period*s),mag=Math.max(fx,fy);
    if(mag>valley*.45){parallel++;if(mag>neighbor)neighbor=mag}
   }
   if(parallel>=2&&valley<neighbor*1.45)continue;
  }
  if(texX[i]>7&&texX[i]>texY[i]*1.2&&valley<52&&dist[i]>56)continue;
  line[i]=valley;
 }
 const midR=Math.max(6,Math.round(Math.min(w,h)/55)),k=Math.max(8,Math.round(midR*1.6));
 const mid=boxBlur(gray,w,h,midR,midR);
 const vfold=new Float32Array(w*h),hfold=new Float32Array(w*h);
 let gx0=w,gy0=h,gx1=0,gy1=0;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  if(!on[y*w+x])continue;if(x<gx0)gx0=x;if(x>gx1)gx1=x;if(y<gy0)gy0=y;if(y>gy1)gy1=y;
 }
 const nearLim=Math.max(48,Math.round(Math.min(w,h)*.16));
 const gh=gy1-gy0+1,topY=Math.max(16,gh*.14),botY=Math.max(16,gh*.18);
 const vstep=new Float32Array(w*h),hstep=new Float32Array(w*h);
 for(let y=k;y<h-k;y++)for(let x=k;x<w-k;x++){
  const i=y*w+x,c=mid[i];
  vfold[i]=Math.max(0,mid[i-k]-c)+Math.max(0,mid[i+k]-c);
  hfold[i]=Math.max(0,mid[i-k*w]-c)+Math.max(0,mid[i+k*w]-c);
  vstep[i]=Math.abs(mid[i+k]-mid[i-k]);
  hstep[i]=Math.abs(mid[i+k*w]-mid[i-k*w]);
 }
 for(let y=k+1;y<h-k-1;y++)for(let x=k+1;x<w-k-1;x++){
  const i=y*w+x,vf=vfold[i],hf=hfold[i],vs=vstep[i],hs=hstep[i];let v=0;
  const near=dist[i]<nearLim,rim=y-gy0<topY||gy1-y<botY;
  const hoodDrape=y-gy0<gh*.36&&dist[i]>18&&vf<36&&vs<24;
  if(vf>24&&vf>=vfold[i-1]&&vf>=vfold[i+1]&&vf>=hf*.65&&near&&!hoodDrape)v=vf;
  if(hf>24&&hf>=hfold[i-w]&&hf>=hfold[i+w]&&hf>=vf*.65&&rim)v=Math.max(v,hf);
  if(vs>16&&vs>=vstep[i-1]&&vs>=vstep[i+1]&&near&&!hoodDrape)v=Math.max(v,vs);
  if(hs>16&&hs>=hstep[i-w]&&hs>=hstep[i+w]&&rim)v=Math.max(v,hs);
  if(v)fold[i]=v;
 }
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
  const i=y*w+x;
  const cdx=Math.abs(coarse[i+1]-coarse[i-1]),cdy=Math.abs(coarse[i+w]-coarse[i-w])*1.25;
  const chroma=Math.max(Math.hypot(chromaR[i+1]-chromaR[i-1],chromaB[i+1]-chromaB[i-1]),Math.hypot(chromaR[i+w]-chromaR[i-w],chromaB[i+w]-chromaB[i-w]));
  edge[i]=Math.max(
   Math.max(0,fineX[i]-texX[i])*1.8,
   Math.max(0,fineY[i]-texY[i]*1.25)*1.8,
   Math.max(0,Math.abs(local[i]-local[i-1])-texX[i]*.55)*1.3,
   Math.max(0,Math.abs(local[i]-local[i-w])-texY[i]*.55)*1.3,
   cdx>24?cdx:0,
   cdy>24?cdy:0,
   chroma>8?chroma:0,
   line[i]*1.7,
   fold[i]*1.05
  );
 }
 // Sewing lines can be either a dark groove or a bright raised stitch.
 const detail=new Float32Array(w*h);
 for(let y=7;y<h-7;y++)for(let x=7;x<w-7;x++){
  const i=y*w+x,c=local[i];
  for(const r of [2,4,6])for(const [dx,dy] of [[1,0],[0,1],[1,1],[1,-1]]){
   const a=local[(y+dy*r)*w+x+dx*r],b=local[(y-dy*r)*w+x-dx*r];
   detail[i]=Math.max(detail[i],Math.min(a,b)-c,c-Math.max(a,b));
  }
 }
 const hang=Math.min(w,h)>=400?hangingCuts(on,vstep,vfold,w,h,gx0,gx1,gy0,gy1,tex):new Uint8Array(w*h);
 const neck=Math.min(w,h)>=400?neckCuts(on,hstep,w,h,gx0,gx1,gy0,gy1):new Uint8Array(w*h);
 const hem=Math.min(w,h)>=400?hemCuts(on,hstep,w,h,gx0,gx1,gy0,gy1):new Uint8Array(w*h);
 let hangN=0;for(let i=0;i<hang.length;i++)if(hang[i])hangN++;
 // Proportional clothing guesses are only proposals: a full outfit changes
 // their scale and can otherwise project hood endpoints through a plain chest.
 for(const cuts of [hang,neck,hem])for(let i=0;i<cuts.length;i++){
  if(!cuts[i])continue;const x=i%w,y=(i-x)/w;let supported=false;
  for(let dy=-3;dy<=3&&!supported;dy++)for(let dx=-3;dx<=3;dx++){
   const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;
   const j=yy*w+xx;if(line[j]>=4||edge[j]>=8){supported=true;break}
  }
  if(!supported)cuts[i]=0;
 }
 hangN=0;for(let i=0;i<hang.length;i++){if(hang[i])hangN++;if(neck[i]||hem[i])hang[i]=1}
 const dist8=new Uint8Array(w*h);for(let i=0;i<dist8.length;i++)dist8[i]=Math.min(255,dist[i]|0);
 return {w,h,edge,gray:coarse,band,line,detail,fold,dist:dist8,tex,studio,hang,neck,hangN};
}
function simplify(points,tolerance=1.5){
 if(points.length<=2)return points.map(p=>p.slice());
 const keep=new Uint8Array(points.length);keep[0]=keep[points.length-1]=1;const stack=[[0,points.length-1]];
 while(stack.length){const[a,b]=stack.pop(),p=points[a],q=points[b],dx=q[0]-p[0],dy=q[1]-p[1],length=dx*dx+dy*dy;let max=tolerance*tolerance,index=-1;
  for(let i=a+1;i<b;i++){const r=points[i],t=length?Math.max(0,Math.min(1,((r[0]-p[0])*dx+(r[1]-p[1])*dy)/length)):0,d=(r[0]-p[0]-t*dx)**2+(r[1]-p[1]-t*dy)**2;if(d>max){max=d;index=i}}
  if(index>=0){keep[index]=1;stack.push([a,index],[index,b])}
 }
 return points.filter((_,i)=>keep[i]).map(p=>p.slice());
}
function region(map,point,threshold=18,options={}){
 return regionFromSeeds(map,[point],threshold,options);
}
function nearestOn(binary,w,h,point,limit=16){
 const x=Math.max(0,Math.min(w-1,Math.round(point[0]))),y=Math.max(0,Math.min(h-1,Math.round(point[1])));
 if(binary[y*w+x])return[x,y];
 for(let r=1;r<=limit;r++)for(let yy=y-r;yy<=y+r;yy++)for(let xx=x-r;xx<=x+r;xx++){
  if(xx<0||yy<0||xx>=w||yy>=h)continue;if(binary[yy*w+xx])return[xx,yy];
 }
 return null;
}
function mergeStops(options,len){
 if(!options?.occupied&&!options?.scope)return options?.barriers||null;
 const stop=options.barriers?Uint8Array.from(options.barriers):new Uint8Array(len);
 if(options.occupied)for(let i=0;i<len;i++)if(options.occupied[i])stop[i]=1;
 if(options.scope)for(let i=0;i<len;i++)if(!options.scope[i])stop[i]=1;
 return stop;
}
function regionFromSeeds(map,points,threshold=18,options={}){
 const {w,h,edge}=map,tone=map.band||map.gray,mask=new Uint8Array(w*h),queue=new Int32Array(w*h);
 let tail=0,head=0,touchesBorder=false,seed=0,seeds=0;
 const color=options.color,reach=6,barriers=mergeStops(options,w*h);
 for(const point of points){
  let x=Math.max(0,Math.min(w-1,Math.round(point[0]))),y=Math.max(0,Math.min(h-1,Math.round(point[1]))),start=y*w+x,best=edge[start];
  const originTone=tone?tone[start]:0;
  for(let r=1;r<=reach;r++)for(let yy=y-r;yy<=y+r;yy++)for(let xx=x-r;xx<=x+r;xx++){
   if(xx<0||yy<0||xx>=w||yy>=h)continue;const j=yy*w+xx;if(barriers?.[j])continue;
   if(tone&&Math.abs(tone[j]-originTone)>18)continue;
   if(edge[j]<best){best=edge[j];start=j}
  }
  if(edge[start]>=threshold||barriers?.[start])continue;
  if(!mask[start]){mask[start]=1;queue[tail++]=start;seed+=tone?tone[start]:0;seeds++}
 }
 if(!tail)return {mask,area:0,touchesBorder:false};
 const mean=seeds?seed/seeds:0,ridge=color!=null?Math.max(28,threshold*.75):Math.max(8,threshold*.45);
 const blocked=(from,to)=>edge[to]>=threshold||barriers?.[to]||(color!=null&&tone&&Math.abs(tone[to]-mean)>color)||(edge[to]>=ridge&&edge[to]>edge[from]+2.5);
 while(head<tail){const i=queue[head++],xx=i%w,yy=Math.floor(i/w);if(!xx||!yy||xx===w-1||yy===h-1)touchesBorder=true;
  for(const j of [xx>0?i-1:-1,xx<w-1?i+1:-1,yy>0?i-w:-1,yy<h-1?i+w:-1])if(j>=0&&!mask[j]&&!blocked(i,j)){mask[j]=1;queue[tail++]=j}
 }
 return {mask,area:tail,touchesBorder};
}
function remainingPanel(map,points,options={}){
 if(!options.occupied||!points.length)return {mask:new Uint8Array(map.w*map.h),area:0,touchesBorder:false};
 const found=compartment(map,points,{...options,kind:'剩余整片'});
 return found.area?found:{mask:found.mask||new Uint8Array(map.w*map.h),area:0,touchesBorder:found.touchesBorder};
}
function suppressDenseMarks(marks,w,h){
 const radius=Math.max(4,Math.round(Math.min(w,h)/80)),src=new Float32Array(marks.length);
 for(let i=0;i<marks.length;i++)src[i]=marks[i];
 const dens=boxBlur(src,w,h,radius,radius),out=new Uint8Array(marks.length);
 const limit=1/(2*radius+1)*2.3;
 for(let i=0;i<marks.length;i++)if(marks[i]&&dens[i]<limit)out[i]=1;
 return out;
}
function smoothMask(mask,w,h,radius){
 if(radius<1)return mask;
 const closed=binaryWindow(binaryWindow(mask,w,h,radius,false),w,h,radius,true);
 return binaryWindow(binaryWindow(closed,w,h,radius,true),w,h,radius,false);
}
function polishPanel(mask,w,h,point,radius){
 const sm=smoothMask(mask,w,h,radius);
 const seed=nearestOn(sm,w,h,point);if(!seed)return {mask,area:0};
 const kept=component(sm,w,h,seed);
 return {mask:kept.mask,area:kept.area};
}
function hemCuts(on,hstep,w,h,gx0,gx1,gy0,gy1){
 const kept=new Uint8Array(w*h),gh=gy1-gy0+1,gw=gx1-gx0+1;
 if(gh<140||gw<80)return kept;
 const y0=gy0+Math.round(gh*.58),y1=gy0+Math.round(gh*.93);
 let bestY=-1,best=0;
 for(let y=y0;y<=y1;y++){
  let s=0,n=0;
  for(let x=gx0;x<=gx1;x++)if(on[y*w+x]){s+=hstep[y*w+x];n++}
  if(n<gw*.28)continue;
  const mean=s/n;
  if(mean>best){best=mean;bestY=y}
 }
 if(bestY<0)return kept;
 let lo=bestY,hi=bestY,peak=best;
 for(let y=bestY;y>=y0;y--){
  let s=0,n=0;for(let x=gx0;x<=gx1;x++)if(on[y*w+x]){s+=hstep[y*w+x];n++}
  if(!n||s/n<peak*.55)break;lo=y;
 }
 for(let y=bestY;y<=y1;y++){
  let s=0,n=0;for(let x=gx0;x<=gx1;x++)if(on[y*w+x]){s+=hstep[y*w+x];n++}
  if(!n||s/n<peak*.55)break;hi=y;
 }
 const y=Math.round((lo+hi)/2);
 if(y-gy0<gh*.72)return kept;
 const xL=gx0+Math.round(gw*.22),xR=gx1-Math.round(gw*.22);
 for(let x=xL;x<=xR;x++){
  if(!on[y*w+x]&&!on[Math.min(h-1,y+1)*w+x])continue;
  for(let dy=-2;dy<=2;dy++)for(let dx=-1;dx<=1;dx++){
   const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;kept[yy*w+xx]=1;
  }
 }
 return kept;
}
function hangingCuts(on,vstep,vfold,w,h,gx0,gx1,gy0,gy1,tex){
 const out=new Uint8Array(w*h),gw=gx1-gx0+1,gh=gy1-gy0+1;
 if(gh<140||gw<80)return out;
 const tLim=8,minRun=Math.max(10,Math.round(gw*.03)),mergeGap=12;
 const leftX=new Int32Array(h).fill(-1),rightX=new Int32Array(h).fill(-1);
 for(let y=gy0+6;y<gy1-6;y++){
  const runs=[];let s=-1;
  for(let x=0;x<w;x++){
   const v=tex?tex[y*w+x]>tLim:on[y*w+x];
   if(v&&s<0)s=x;
   if((!v||x===w-1)&&s>=0){
    const e=v&&x===w-1?x:x-1;
    if(e-s+1>=minRun){
     if(runs.length&&s-runs[runs.length-1][1]<=mergeGap)runs[runs.length-1][1]=e;
     else runs.push([s,e]);
    }
    s=-1;
   }
  }
  if(runs.length<2)continue;
  const mid=(gx0+gx1)/2;
  const lefts=runs.filter(r=>r[1]<mid&&r[0]<gx0+gw*.45);
  const rights=runs.filter(r=>r[0]>mid&&r[1]>gx1-gw*.45);
  const bodies=runs.filter(r=>r[0]<mid&&r[1]>mid);
  if(!lefts.length||!rights.length||!bodies.length)continue;
  const sleeveL=lefts[0][1],sleeveR=rights[rights.length-1][0],bodyL=bodies[0][0],bodyR=bodies[bodies.length-1][1];
  if(bodyL-sleeveL<26||sleeveR-bodyR<26)continue;
  const gL=sleeveL+Math.round((bodyL-sleeveL)*.22),gR=sleeveR-Math.round((sleeveR-bodyR)*.22);
  leftX[y]=snapCrease(vfold,vstep,w,y,gL-8,gL+8,0);
  rightX[y]=snapCrease(vfold,vstep,w,y,gR-8,gR+8,0);
 }
 function collect(xs){
  const pts=[];
  for(let y=0;y<h;y++)if(xs[y]>=0)pts.push([y,xs[y]]);
  if(pts.length<14)return [];
  let best=0,a=0,b=0,run=0;
  for(let i=1;i<=pts.length;i++){
    const gap=i<pts.length?pts[i][0]-pts[i-1][0]:999;
    if(gap<=16)run++;
   else{
    if(run>best){best=run;b=i-1;a=i-1-run}
    run=0;
   }
  }
  if(b-a+1<14)return [];
  return pts.slice(a,b+1);
 }
 function paintSide(pts,side){
  if(pts.length<14)return;
  const y0=pts[0][0],y1=pts[pts.length-1][0],byY=new Int32Array(h).fill(-1);
  for(const [y,x] of pts)byY[y]=x;
  let prev=pts[0][1];
  for(let y=y0;y<=y1;y++){
   if(byY[y]<0){
    let n=y+1;while(n<=y1&&byY[n]<0)n++;
    if(n>y1)byY[y]=prev;
    else byY[y]=Math.round(prev+(byY[n]-prev)/(n-(y-1)));
   }
   prev=byY[y];
  }
  const topLimit=gy0+Math.round(gh*.22),extendDown=Math.max(18,Math.round(gh*.08));
  let xTop=byY[y0];
  for(let y=y0-1;y>=topLimit;y--){
   const lo=Math.max(1,xTop-6),hi=Math.min(w-2,xTop+6);
   const snapped=snapCrease(vfold,vstep,w,y,lo,hi,0);
   xTop=Math.round(xTop*.65+snapped*.35);byY[y]=xTop;
  }
  let xBot=byY[y1];
  for(let y=y1+1;y<=Math.min(gy1-4,y1+extendDown);y++){
   const lo=Math.max(1,xBot-6),hi=Math.min(w-2,xBot+6);
   xBot=Math.round(xBot*.65+snapCrease(vfold,vstep,w,y,lo,hi,0)*.35);byY[y]=xBot;
  }
  for(let y=0;y<h;y++)if(byY[y]>=0){
   const x=byY[y];
   for(let dy=-1;dy<=1;dy++)for(let dx=-2;dx<=2;dx++){
    const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;out[yy*w+xx]=1;
   }
  }
 }
 paintSide(collect(leftX),-1);paintSide(collect(rightX),1);
 return out;
}
function snapCrease(vfold,vstep,w,y,lo,hi,inward){
 let x0=Math.max(1,Math.min(lo,hi)),x1=Math.min(w-2,Math.max(lo,hi));
 if(x1-x0<4)return Math.round((x0+x1)/2);
 let best=-1,bx=Math.round((x0+x1)/2);
 for(let x=x0;x<=x1;x++){
  const s=(vfold?vfold[y*w+x]:0)*1.15+(vstep?vstep[y*w+x]:0);
  if(s>best){best=s;bx=x}
 }
 if(inward>0){
  for(let x=x1;x>=x0;x--){
   const s=(vfold?vfold[y*w+x]:0)*1.15+(vstep?vstep[y*w+x]:0);
   if(s>=best*.72){bx=x;break}
  }
 }else if(inward<0){
  for(let x=x0;x<=x1;x++){
   const s=(vfold?vfold[y*w+x]:0)*1.15+(vstep?vstep[y*w+x]:0);
   if(s>=best*.72){bx=x;break}
  }
 }
 return bx;
}
function neckCuts(on,hstep,w,h,gx0,gx1,gy0,gy1){
 const kept=new Uint8Array(w*h),gh=gy1-gy0+1,gw=gx1-gx0+1;
 if(gh<120||gw<80)return kept;
 let hoodL=gx0,hoodR=gx1,hoodW=gw;
 for(let y=gy0+4;y<=gy0+Math.round(gh*.2);y++){
  let L=-1,R=-1;for(let x=gx0;x<=gx1;x++)if(on[y*w+x]){if(L<0)L=x;R=x}
  if(L>=0&&R-L>gw*.1&&R-L<hoodW){hoodW=R-L;hoodL=L;hoodR=R}
 }
 const pad=Math.round(hoodW*.08);
 const x0=Math.max(gx0+8,hoodL-pad),x1=Math.min(gx1-8,hoodR+pad);
 const y0=gy0+Math.round(gh*.27),y1=gy0+Math.round(gh*.40);
 const k=Math.max(8,Math.round(Math.min(w,h)/55*1.6));
 const col=new Int32Array(w).fill(-1);
 for(let x=x0;x<=x1;x++){
  let t=-1,b=-1;
  for(let y=gy0;y<=gy1;y++)if(on[y*w+x]){if(t<0)t=y;b=y}
  if(t<0)continue;
  const a=Math.max(t+k,y0),c=Math.min(b-Math.round(gh*.2),y1);
  if(c-a<10)continue;
  let best=0,by=-1,sum=0,n=0;
  for(let y=a;y<=c;y++){const s=hstep[y*w+x];sum+=s;n++;if(s>best){best=s;by=y}}
  const mean=n?sum/n:0;
  if(by<0||best<=7||best<=mean*1.22)continue;
  let ly=-1;
  for(let y=a;y<=c;y++){
   const s=hstep[y*w+x];
   if(s>=best*.55&&s>mean*1.15&&s>=hstep[y*w+x-w]&&s>=hstep[y*w+x+w])ly=y;
  }
  if(ly>by+6)by=ly;
  col[x]=by;
 }
 let ys=[];
 for(let x=x0;x<=x1;x++)if(col[x]>=0)ys.push(col[x]);
 if(ys.length<Math.max(16,Math.round(hoodW*.12)))return kept;
 ys.sort((a,b)=>a-b);
 let gap=0,at=0;
 for(let i=1;i<ys.length;i++)if(ys[i]-ys[i-1]>gap){gap=ys[i]-ys[i-1];at=i}
 if(gap>=14&&at>ys.length*.18&&at<ys.length*.82){
  const low=ys.slice(at);
  if(low.length>=Math.max(8,Math.round(ys.length*.28)))ys=low;
 }
 const med=ys[ys.length>>1],slack=Math.max(22,Math.round(gh*.04));
 for(let x=x0;x<=x1;x++)if(col[x]>=0&&Math.abs(col[x]-med)>slack)col[x]=-1;
 let xL=-1,xR=-1,marked=0;
 for(let x=x0;x<=x1;x++)if(col[x]>=0){if(xL<0)xL=x;xR=x;marked++}
 if(xL<0||xR-xL<hoodW*.28||marked<Math.max(10,Math.round(hoodW*.08)))return kept;
 xL=Math.min(xL,hoodL+2);xR=Math.max(xR,hoodR-2);
 if(xR-xL<hoodW*.35)return kept;
 if(col[xL]<0)col[xL]=med;if(col[xR]<0)col[xR]=med;
 function paint(x,y){
  for(let dy=-2;dy<=2;dy++)for(let dx=-1;dx<=1;dx++){
   const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;kept[yy*w+xx]=1;
  }
 }
 for(let x=xL;x<=xR;x++){
  if(col[x]<0){
   let a=x-1;while(a>=xL&&col[a]<0)a--;
   let b=x+1;while(b<=xR&&col[b]<0)b++;
   if(a>=xL&&b<=xR)col[x]=Math.round(col[a]+(col[b]-col[a])*(x-a)/(b-a));
  }
  if(col[x]>=0)paint(x,col[x]);
 }
 for(const x of [xL,xR]){
  if(col[x]<0)continue;
  for(let y=col[x];y>=gy0;y--){
   if(!on[y*w+x])break;
   paint(x,y);
  }
 }
 return kept;
}
function seamMarks(map,options={}){
 if(!map.line&&!map.fold&&!map.hang)return null;
 const {w,h}=map;
 if(options.detail&&map.detail){
  const low=options.low??4,high=options.high??8;
  if(!map.detailSkeletons)map.detailSkeletons=new Map();const key=low+':'+high;
  if(!map.detailSkeletons.has(key)){
   if(map.detailSkeletons.size>=4)map.detailSkeletons.delete(map.detailSkeletons.keys().next().value);
   map.detailSkeletons.set(key,thinSeams(hysteresis(map.detail,w,h,low,high),w,h));
  }
  const marks=map.detailSkeletons.get(key);
  return keepLong(bridgeSeams(marks,options.barriers,w,h,Math.max(12,Math.round(Math.min(w,h)/22))),w,h,18,true);
 }
 let marks=options.skipLineMarks?new Uint8Array(w*h):map.line?hysteresis(map.line,w,h,options.low??7,options.high??11):new Uint8Array(w*h);
 if(!options.skipLineMarks)marks=suppressDenseMarks(marks,w,h);
 if(map.fold){const extra=hysteresis(map.fold,w,h,options.foldLow??16,options.foldHigh??26);for(let i=0;i<marks.length;i++)if(extra[i])marks[i]=1}
 marks=bridgeSeams(marks,options.barriers,w,h,options.bridge??Math.max(16,Math.round(Math.min(w,h)/32)));
 marks=keepLong(marks,w,h,options.minSpan??Math.max(18,Math.round(Math.min(w,h)/36)));
 if(map.hang)for(let i=0;i<marks.length;i++)if(map.hang[i])marks[i]=1;
 return marks;
}
function compartment(map,points,options={}){
 const {w,h}=map;if(!points.length)return {mask:new Uint8Array(w*h),area:0,touchesBorder:false};
 const radius=options.radius??Math.max(2,Math.round(Math.min(w,h)/180));
 const seal=options.seal??Math.max(4,Math.round(Math.min(w,h)/90));
 const marks=seamMarks(map,options);
 const thick=marks?binaryWindow(marks,w,h,1,false):null;
 const studio=studioFromCorners(map);
 const sil=options.barriers?Uint8Array.from(options.barriers):new Uint8Array(w*h);
 if(studio)for(let i=0;i<sil.length;i++)if(studio[i])sil[i]=1;
 const cuts=silhouetteCuts(sil,w,h,Math.round(points[0][1]));
 const stop=options.barriers?Uint8Array.from(options.barriers):new Uint8Array(w*h);
 let occupiedWall=null,scopeWall=null;
 if(thick)for(let i=0;i<stop.length;i++)if(thick[i])stop[i]=1;
 if(map.fold&&Math.min(w,h)>=400){
  const fat=binaryWindow(hysteresis(map.fold,w,h,16,26),w,h,3,false);
  for(let i=0;i<stop.length;i++)if(fat[i])stop[i]=1;
 }
 if(map.hang){
  const fatH=binaryWindow(map.hang,w,h,2,false);
  for(let i=0;i<stop.length;i++)if(fatH[i]||map.hang[i])stop[i]=1;
 }
 if(cuts)for(let i=0;i<stop.length;i++)if(cuts[i])stop[i]=1;
 if(options.occupied){
  occupiedWall=binaryWindow(options.occupied,w,h,seal,false);
  for(let i=0;i<stop.length;i++)if(occupiedWall[i]||options.occupied[i])stop[i]=1;
 }
 if(options.scope){
  const outside=new Uint8Array(w*h);for(let i=0;i<outside.length;i++)if(!options.scope[i])outside[i]=1;
  scopeWall=binaryWindow(outside,w,h,Math.max(2,Math.round(seal/2)),false);
  for(let i=0;i<stop.length;i++)if(scopeWall[i]||!options.scope[i])stop[i]=1;
 }
 const threshold=Math.max(options.threshold??48,36);
 if(studio)for(let i=0;i<stop.length;i++)if(studio[i])stop[i]=1;
 const ribbedSeed=map.tex?map.tex[Math.max(0,Math.min(w*h-1,Math.round(points[0][1])*w+Math.round(points[0][0])))]>10:false;
 const color=options.color??(ribbedSeed?72:52);
 const found=regionFromSeeds(map,points,threshold,{barriers:stop,color});
 if(!found.area)return found;
 const grown=binaryWindow(found.mask,w,h,Math.max(radius,seal),false);
 const tone=map.band||map.gray,lum=map.gray;
 let seedGray=0,seedLum=0,nGray=0;
 for(const point of points){const x=Math.max(0,Math.min(w-1,Math.round(point[0]))),y=Math.max(0,Math.min(h-1,Math.round(point[1])));seedGray+=tone?tone[y*w+x]:0;seedLum+=lum?lum[y*w+x]:0;nGray++}
 seedGray=nGray?seedGray/nGray:0;seedLum=nGray?seedLum/nGray:0;
 for(let i=0;i<grown.length;i++){
  if(!grown[i])continue;
  if(options.occupied?.[i]||options.barriers?.[i]||(options.scope&&!options.scope[i])||marks?.[i]||cuts?.[i]||map.hang?.[i])grown[i]=0;
  else if(tone&&Math.abs(tone[i]-seedGray)>color)grown[i]=0;
  else if(lum&&seedLum-lum[i]>90)grown[i]=0;
  else if(!found.mask[i]&&!thick?.[i]&&!occupiedWall?.[i]&&!scopeWall?.[i])grown[i]=0;
 }
 const seed=nearestOn(grown,w,h,points[0]);if(!seed)return {mask:grown,area:0,touchesBorder:found.touchesBorder};
 const kept=component(grown,w,h,seed);
 const allowed=allowedArea(map,options),limit=allowed*.72,min=Math.max(12,w*h*.0002);
 const looser=()=>compartment(map,points,{...options,loose:true,color:options.color==null?64:Math.max(options.color,48),minSpan:Math.max(36,Math.round(Math.min(w,h)/18))});
 if(kept.area>limit)return {mask:kept.mask,area:0,touchesBorder:found.touchesBorder};
 if(kept.area<min)return options.loose?{mask:kept.mask,area:0,touchesBorder:found.touchesBorder}:looser();
 if(!options.loose&&options.color==null&&kept.area<allowed*.045){
  const wider=looser();
  if(wider.area>kept.area*1.25&&wider.area<=limit)return wider;
 }
 const ribbed=ribbedSeed;
 const polished=polishPanel(kept.mask,w,h,points[0],Math.max(2,Math.round(Math.min(w,h)/(ribbed?110:160))));
 function clipWalls(mask){
  if(!marks&&!map.hang)return null;
  const clip=Uint8Array.from(mask);
  for(let i=0;i<clip.length;i++)if(marks?.[i]||map.hang?.[i])clip[i]=0;
  const at=nearestOn(clip,w,h,points[0]);if(!at)return null;
  const part=component(clip,w,h,at);
  return part.area>=min&&part.area<=limit?part:null;
 }
 if(polished.area>=min&&polished.area<=limit){
  const clipped=clipWalls(polished.mask);
  if(clipped)return {mask:clipped.mask,area:clipped.area,touchesBorder:false,kind:options.kind||'整片停缝',threshold};
  return {mask:polished.mask,area:polished.area,touchesBorder:false,kind:options.kind||'整片停缝',threshold};
 }
 const clippedKept=clipWalls(kept.mask);
 if(clippedKept)return {mask:clippedKept.mask,area:clippedKept.area,touchesBorder:false,kind:options.kind||'整片停缝',threshold};
 return {mask:kept.mask,area:kept.area,touchesBorder:false,kind:options.kind||'整片停缝',threshold};
}
function binaryWindow(binary,w,h,radius,all){
 const stride=w+1,integral=new Uint32Array(stride*(h+1)),result=new Uint8Array(w*h);
 for(let y=0;y<h;y++){let sum=0;for(let x=0;x<w;x++){sum+=binary[y*w+x];integral[(y+1)*stride+x+1]=integral[y*stride+x+1]+sum}}
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const a=Math.max(0,x-radius),b=Math.min(w,x+radius+1),c=Math.max(0,y-radius),d=Math.min(h,y+radius+1),sum=integral[d*stride+b]-integral[c*stride+b]-integral[d*stride+a]+integral[c*stride+a];result[y*w+x]=all?+(sum===(b-a)*(d-c)):+(sum>0)}
 return result;
}
function hysteresis(src,w,h,low,high){
 const out=new Uint8Array(w*h),q=new Int32Array(w*h);let head=0,tail=0;
 for(let i=0;i<src.length;i++)if(src[i]>=high){out[i]=1;q[tail++]=i}
 while(head<tail){const i=q[head++],x=i%w,y=(i-x)/w;
  for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
   if(!dx&&!dy)continue;const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;const j=yy*w+xx;
   if(!out[j]&&src[j]>=low){out[j]=1;q[tail++]=j}}}
 return out;
}
function keepLong(marks,w,h,minSpan,network=false){
 const seen=new Uint8Array(marks.length),out=new Uint8Array(marks.length),q=new Int32Array(marks.length);
 for(let s=0;s<marks.length;s++){
  if(!marks[s]||seen[s])continue;let head=0,tail=0,x0=w,y0=h,x1=0,y1=0;q[tail++]=s;seen[s]=1;
  while(head<tail){const i=q[head++],x=i%w,y=(i-x)/w;if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;
   for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
    if(!dx&&!dy)continue;const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;const j=yy*w+xx;
    if(marks[j]&&!seen[j]){seen[j]=1;q[tail++]=j}}}
  const span=Math.max(x1-x0,y1-y0),thick=Math.min(x1-x0,y1-y0)+1;
  if(span>=minSpan&&(network||tail<w*h*.02&&span>=thick*2.6&&tail<=span*6))for(let k=0;k<tail;k++)out[q[k]]=1;
 }
 return out;
}
function thinSeams(marks,w,h){
 const out=Uint8Array.from(marks),drop=[];
 for(let round=0;round<30;round++){
  let changed=0;
  for(let pass=0;pass<2;pass++){
   drop.length=0;
   for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
    const i=y*w+x;if(!out[i])continue;
    const p=[out[i-w],out[i-w+1],out[i+1],out[i+w+1],out[i+w],out[i+w-1],out[i-1],out[i-w-1]];
    const n=p.reduce((s,v)=>s+v,0);if(n<2||n>6)continue;
    let transitions=0;for(let k=0;k<8;k++)if(!p[k]&&p[(k+1)%8])transitions++;
    if(transitions!==1)continue;
    if(pass===0?(p[0]*p[2]*p[4]||p[2]*p[4]*p[6]):(p[0]*p[2]*p[6]||p[0]*p[4]*p[6]))continue;
    drop.push(i);
   }
   for(const i of drop)out[i]=0;changed+=drop.length;
  }
  if(!changed)break;
 }
 return out;
}
function drawLine(out,w,h,a,b){
 let x0=a%w,y0=(a-x0)/w,x1=b%w,y1=(b-x1)/w;const n=Math.max(1,Math.round(Math.hypot(x1-x0,y1-y0)));
 for(let k=0;k<=n;k++){
  const x=Math.max(0,Math.min(w-1,Math.round(x0+(x1-x0)*k/n))),y=Math.max(0,Math.min(h-1,Math.round(y0+(y1-y0)*k/n)));out[y*w+x]=1;
 }
}
function bridgeSeams(marks,barriers,w,h,maxDist){
 const out=Uint8Array.from(marks);
 for(let i=0;i<marks.length;i++){
  if(!marks[i])continue;const x=i%w,y=(i-x)/w;let count=0,sx=0,sy=0,angle=0;
  for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
   if(!dx&&!dy)continue;const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=w||yy>=h)continue;
   if(marks[yy*w+xx]){count++;sx+=dx;sy+=dy;angle+=dx*dx+dy*dy>1?1:0}}
  if(count!==1)continue;
  const len=Math.hypot(sx,sy)||1,ux=-sx/len,uy=-sy/len;let hit=-1;
  for(let t=3;t<=maxDist&&hit<0;t++){
   const dirs=[[ux,uy],[ux-.35*uy,uy+.35*ux],[ux+.35*uy,uy-.35*ux]];
   for(const [dx,dy] of dirs){
    const xx=Math.round(x+dx*t),yy=Math.round(y+dy*t);
    if(xx<1||yy<1||xx>=w-1||yy>=h-1)continue;const j=yy*w+xx;
    if(marks[j]&&Math.hypot(xx-x,yy-y)>2){hit=j;break}
    if(barriers?.[j]){hit=j;break}
   }
  }
  if(hit>=0)drawLine(out,w,h,i,hit);
 }
 return out;
}
function silhouetteCuts(barriers,w,h,seedY){
 if(!barriers)return null;
 const rows=new Int32Array(h),extra=new Uint8Array(w*h),win=Math.max(12,Math.round(h/40));
 for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(!barriers[y*w+x])rows[y]++;
 for(let y=win;y<h-win;y++){
  if(!rows[y]||Math.abs(y-seedY)<win)continue;
  let above=0,below=0;for(let k=8;k<=win;k++){if(rows[y-k]>above)above=rows[y-k];if(rows[y+k]>below)below=rows[y+k]}
  if(above<30||below<30||rows[y]>=above*.78||rows[y]>below*1.08||above-rows[y]<18)continue;
  for(let x=0;x<w;x++)if(!barriers[y*w+x]){extra[y*w+x]=1;if(y+1<h)extra[(y+1)*w+x]=1}
 }
 return extra;
}
function seamWall(map,options={}){
 const marks=seamMarks(map,options);if(!marks)return null;
 const radius=options.radius??1;
 return binaryWindow(marks,map.w,map.h,radius,false);
}
function visibleSeam(map,point,options={}){
 const marks=seamMarks(map,options);if(!marks)return null;
 const {w,h}=map,radius=options.radius??1;
 const wall=binaryWindow(marks,w,h,radius,false);
 const stop=options.barriers?Uint8Array.from(options.barriers):new Uint8Array(w*h);
 const cuts=silhouetteCuts(options.barriers,w,h,Math.round(point[1]));
 for(let i=0;i<wall.length;i++)if(wall[i]||options.occupied?.[i]||options.scope&&!options.scope[i]||cuts?.[i])stop[i]=1;
 const found=region(map,point,Infinity,{barriers:stop});
 const limit=allowedArea(map,options)*.5;
 const framed=!!(options.barriers||options.scope||options.occupied);
 if((found.touchesBorder&&!framed)||found.area<Math.max(12,w*h*.0002)||found.area>limit)return null;
 const grown=binaryWindow(found.mask,w,h,radius,false);
 for(let i=0;i<grown.length;i++){
  if(!grown[i])continue;
  if(options.occupied?.[i]||options.barriers?.[i]||(options.scope&&!options.scope[i])||marks[i]||cuts?.[i])grown[i]=0;
  else if(!found.mask[i]&&!wall[i])grown[i]=0;
 }
 const seed=nearestOn(grown,w,h,point);if(!seed)return null;
 const kept=component(grown,w,h,seed);
 if(kept.area<Math.max(12,w*h*.0002)||kept.area>limit)return null;
 const polished=polishPanel(kept.mask,w,h,point,Math.max(2,Math.round(Math.min(w,h)/160)));
 if(polished.area>=Math.max(12,w*h*.0002)&&polished.area<=limit)return {mask:polished.mask,area:polished.area,touchesBorder:false,kind:'明缝闭合',threshold:options.high??13};
 return {mask:kept.mask,area:kept.area,touchesBorder:false,kind:'明缝闭合',threshold:options.high??13};
}
function panelRegion(map,point,options={}){
 if(!map.detail)return null;
 const at=p=>Math.max(0,Math.min(map.h-1,Math.round(p[1])))*map.w+Math.max(0,Math.min(map.w-1,Math.round(p[0])));
 const choices=[];
 for(const high of [8,10,12]){
  const result=visibleSeam(map,point,{...options,detail:true,high,low:high/2});
  if(!result||!result.mask[at(point)]||(options.avoid||[]).some(p=>result.mask[at(p)]))continue;
  const stats=choiceStats(map,result.mask);
  if(stats.compact>=.08)choices.push({...result,compact:stats.compact,kind:'稳定接缝衣片'});
 }
 if(choices.length<2)return null;
 choices.sort((a,b)=>a.area-b.area);
 const middle=choices[Math.floor(choices.length/2)];let agreements=0;
 for(const other of choices){
  let intersection=0;for(let i=0;i<middle.mask.length;i++)if(middle.mask[i]&&other.mask[i])intersection++;
  if(intersection/(middle.area+other.area-intersection)>=.75)agreements++;
 }
 return agreements>=2?middle:null;
}
function closedRegion(map,point,threshold=18,options={}){
 const {w,h}=map,src=map.line||map.edge,t=map.line?Math.min(11,threshold):threshold;
 const radius=Math.max(1,Math.min(5,Math.ceil((options.gap??4)/2))),boundary=new Uint8Array(w*h);
 for(let i=0;i<boundary.length;i++)boundary[i]=src[i]>=t?1:0;
 const closed=binaryWindow(binaryWindow(boundary,w,h,radius,false),w,h,radius,true);
 for(let i=0;i<closed.length;i++)closed[i]|=boundary[i]|(options.barriers?.[i]?1:0)|(options.occupied?.[i]?1:0)|(options.scope&&!options.scope[i]?1:0);
 const found=region(map,point,Infinity,{barriers:closed});
 const limit=allowedArea(map,options)*.5;
 const framed=!!(options.barriers||options.scope||options.occupied);
 return (!found.touchesBorder||framed)&&found.area>=Math.max(12,w*h*.0002)&&found.area<=limit?{...found,threshold,kind:'短断缝闭合'}:null;
}
function component(binary,w,h,point){
 const mask=new Uint8Array(w*h),queue=new Int32Array(w*h);let total=0,head=0,tail=0;
 for(const value of binary)if(value)total++;
 const x=Math.round(point[0]),y=Math.round(point[1]);if(x<0||y<0||x>=w||y>=h||!binary[y*w+x])return{mask,area:0,total};
 mask[y*w+x]=1;queue[tail++]=y*w+x;
 while(head<tail){const i=queue[head++],xx=i%w,yy=Math.floor(i/w);for(const j of [xx?i-1:-1,xx<w-1?i+1:-1,yy?i-w:-1,yy<h-1?i+w:-1])if(j>=0&&binary[j]&&!mask[j]){mask[j]=1;queue[tail++]=j}}
 return{mask,area:tail,total};
}
function choiceStats(map,mask,options={}){
 const {w,h,edge}=map;let area=0,perim=0,border=0,inside=0,interior=0;
 for(let i=0;i<mask.length;i++){
  if(!mask[i])continue;area++;
  const x=i%w,y=(i-x)/w,open=!x||!y||x===w-1||y===h-1||!mask[i-1]||!mask[i+1]||!mask[i-w]||!mask[i+w];
  if(open){perim++;border+=edge[i]}
  else{interior++;inside+=edge[i]}
 }
 const boundary=perim?border/perim:0,inner=interior?inside/interior:boundary,size=area/(w*h);
 const compact=perim?4*Math.PI*area/(perim*perim):0;
 let score=area<Math.max(24,w*h*.001)?0:(boundary+.4)/(inner+.4)*Math.min(3,1+boundary/12)*Math.log(1+area)*(.25+.75*Math.min(1,compact*4))/(1+Math.max(0,size-.42)*8);
 if(options.seed){const x=Math.round(options.seed[0]),y=Math.round(options.seed[1]);if(x<0||y<0||x>=w||y>=h||!mask[y*w+x])score*=.05}
 if(options.coverage!=null)score*=.25+.75*options.coverage;
 return {area,perim,boundary,inner,score,compact};
}
function growCore(map,point,options={}){
 const tone=map.band||map.gray;if(!tone)return null;
 const {w,h,edge}=map;
 const hangN=map.hangN||0;
 const maxEdge=options.coreEdge??(hangN>80?34:10);
 const maxColor=options.coreColor??(hangN>80?56:22);
 let barriers=mergeStops(options,w*h);
 if(map.hang||map.neck){
  barriers=barriers?Uint8Array.from(barriers):new Uint8Array(w*h);
  if(map.hang){const fat=binaryWindow(map.hang,w,h,2,false);for(let i=0;i<barriers.length;i++)if(map.hang[i]||fat[i])barriers[i]=1}
  if(map.neck)for(let i=0;i<barriers.length;i++)if(map.neck[i])barriers[i]=1;
 }
 const x=Math.max(0,Math.min(w-1,Math.round(point[0]))),y=Math.max(0,Math.min(h-1,Math.round(point[1])));
 const start=y*w+x,seed=tone[start],lum=map.gray,seedLum=lum?lum[start]:0,mask=new Uint8Array(w*h),queue=new Int32Array(w*h);
 if(barriers?.[start]||edge[start]>=Math.max(maxEdge*1.6,28))return null;
 let head=0,tail=0,touchesBorder=false;mask[start]=1;queue[tail++]=start;
 while(head<tail){
  const i=queue[head++],xx=i%w,yy=Math.floor(i/w);if(!xx||!yy||xx===w-1||yy===h-1)touchesBorder=true;
  for(const j of [xx?i-1:-1,xx<w-1?i+1:-1,yy?i-w:-1,yy<h-1?i+w:-1]){
   if(j<0||mask[j]||edge[j]>=maxEdge||Math.abs(tone[j]-seed)>maxColor||barriers?.[j])continue;
   if(lum&&seedLum>140&&lum[j]<Math.max(52,seedLum*.28))continue;
   mask[j]=1;queue[tail++]=j;
  }
 }
 fillBinaryHoles(mask,w,h);
 if(barriers)for(let i=0;i<mask.length;i++)if(barriers[i])mask[i]=0;
 if(lum&&seedLum>140)for(let i=0;i<mask.length;i++)if(lum[i]<Math.max(52,seedLum*.28))mask[i]=0;
 const kept=component(mask,w,h,[x,y]);
 tail=kept.area;
 const framed=!!(options.barriers||options.scope||options.occupied),cap=Math.min(w*h*.4,allowedArea(map,options)*.72);
 return (!touchesBorder||framed)&&tail>=Math.max(24,w*h*.0003)&&tail<=cap?{mask:kept.mask,area:tail,kind:'颜色整片'}:null;
}
function axisPoints(map,point,options={}){
 const core=growCore(map,point,options);if(!core)return null;
 const {w,h}=map,{mask,area}=core,step=Math.max(1,Math.floor(area/5000));
 let sx=0,sy=0,n=0;
 for(let i=0;i<mask.length;i+=step)if(mask[i]){sx+=i%w;sy+=Math.floor(i/w);n++}
 if(n<16)return null;
 const mx=sx/n,my=sy/n;let xx=0,xy=0,yy=0;n=0;
 for(let i=0;i<mask.length;i+=step)if(mask[i]){const x=i%w-mx,y=Math.floor(i/w)-my;xx+=x*x;xy+=x*y;yy+=y*y;n++}
 xx/=n;xy/=n;yy/=n;
 const angle=.5*Math.atan2(2*xy,xx-yy||1e-6),dx=Math.cos(angle),dy=Math.sin(angle);
 let tMin=Infinity,tMax=-Infinity;
 for(let i=0;i<mask.length;i+=step)if(mask[i]){const t=(i%w-mx)*dx+(Math.floor(i/w)-my)*dy;if(t<tMin)tMin=t;if(t>tMax)tMax=t}
 if(tMax-tMin<Math.max(22,.05*Math.max(w,h)))return null;
 const count=Math.max(3,Math.min(8,Math.ceil((tMax-tMin)/28)+1)),points=[];
 for(let k=0;k<count;k++){
  const t=tMin+(tMax-tMin)*k/(count-1);let x=Math.round(mx+dx*t),y=Math.round(my+dy*t),found=mask[y*w+x]?[x,y]:null;
  for(let r=1;!found&&r<=10;r++){
   for(let yy=y-r;yy<=y+r&&!found;yy++)for(let xx=x-r;xx<=x+r;xx++)if(xx>=0&&yy>=0&&xx<w&&yy<h&&mask[yy*w+xx])found=[xx,yy];
  }
  if(found&&(!points.length||Math.hypot(found[0]-points.at(-1)[0],found[1]-points.at(-1)[1])>=4))points.push(found);
 }
 return points.length>=3?points:null;
}
function allowedArea(map,options){
 let n=map.w*map.h;
 if(options?.scope){let a=0;for(const v of options.scope)if(v)a++;if(a)n=a;return n}
 if(options?.barriers){let a=0;for(const v of options.barriers)if(!v)a++;if(a)n=a}
 return n;
}
function regions(map,point,threshold=18,options={}){
 const candidates=[],values=[...new Set([1.8,1.4,1.1,1,.75,.5,.35].map(f=>Math.max(8,Math.round(threshold*f))))],limit=allowedArea(map,options)*.5;
 const framed=!!(options.barriers||options.scope||options.occupied);
 function keep(result,kind,value,allowBorder=false){
  const cap=(kind.includes('整片')||kind.includes('剩余')||kind.includes('颜色'))?allowedArea(map,options)*.72:limit;
  if(!result||(!allowBorder&&!framed&&result.touchesBorder)||result.area<Math.max(12,map.w*map.h*.0002)||result.area>cap)return;
  if(candidates.some(r=>Math.abs(r.area-result.area)/Math.max(r.area,result.area)<.08))return;
  candidates.push({...result,threshold:value,kind});
 }
 if(map.detail)keep(visibleSeam(map,point,{...options,detail:true,high:8,low:4}),'细缝闭合',8);
 if(options.scope||options.occupied)keep(compartment(map,[point],{...options,threshold:Math.max(threshold*2,48),color:32}),options.occupied?'剩余整片':'整片停缝',Math.max(threshold*2,48),true);
 keep(compartment(map,[point],{...options,threshold:Math.max(threshold*2,48)}),options.occupied?'剩余整片':'整片停缝',Math.max(threshold*2,48),true);
 if((map.hangN||0)>80)keep(compartment(map,[point],{...options,threshold:Math.max(threshold*2,48),skipLineMarks:true}),options.occupied?'剩余整片':'整片停缝',Math.max(threshold*2,48),true);
 {
  const marks=seamMarks(map,options),stop=mergeStops(options,map.w*map.h)||new Uint8Array(map.w*map.h);
  const thick=marks?binaryWindow(marks,map.w,map.h,1,false):null;
  if(thick)for(let i=0;i<stop.length;i++)if(thick[i])stop[i]=1;
  const studio=studioFromCorners(map);
  if(studio)for(let i=0;i<stop.length;i++)if(studio[i])stop[i]=1;
  if(map.hang){const fatH=binaryWindow(map.hang,map.w,map.h,2,false);for(let i=0;i<stop.length;i++)if(fatH[i]||map.hang[i])stop[i]=1}
  if(map.neck)for(let i=0;i<stop.length;i++)if(map.neck[i])stop[i]=1;
  keep(growCore(map,point,{barriers:stop,coreEdge:18,coreColor:32}),'颜色整片',18,true);
 }
 for(const value of values)keep(region(map,point,value,options),'裁边 '+value,value);
 keep(visibleSeam(map,point,options),'明缝闭合',13);
 keep(visibleSeam(map,point,{...options,radius:Math.max(4,Math.round(Math.min(map.w,map.h)/120)),high:11,low:7,bridge:Math.max(16,Math.round(Math.min(map.w,map.h)/36))}),'明缝闭合',11);
 keep(closedRegion(map,point,Math.max(10,Math.round(threshold*.5)),{...options,gap:6}),'短断缝闭合',12);
 if(options.occupied)keep(remainingPanel(map,[point],{...options,threshold:Math.max(threshold*2,48)}),'剩余整片',Math.max(threshold*2,48),true);
 return candidates;
}
function strokeRegions(map,points,threshold=18,options={}){
 const samples=sampleStroke(points,options.maxSamples??16),candidates=[],limit=allowedArea(map,options)*.5;
 const framed=!!(options.barriers||options.scope||options.occupied);
 // A hint stroke inside one panel must have the same whole-panel options as a
 // click. Unioning floods from many fabric grooves can leak across every seam.
 if(samples.length)for(const result of regions(map,samples[Math.floor(samples.length/2)],threshold,options)){
  let inside=0;for(const [x,y] of samples)if(result.mask[Math.max(0,Math.min(map.h-1,Math.round(y)))*map.w+Math.max(0,Math.min(map.w-1,Math.round(x)))])inside++;
  if(inside>=samples.length*.7)candidates.push({...result,coverage:inside/samples.length});
 }
 for(const value of [...new Set([1.8,1.4,1.1,1,.7,.45].map(f=>Math.max(8,Math.round(threshold*f))))]){
  const result=regionFromSeeds(map,samples,value,options);
  if((result.touchesBorder&&!framed)||result.area<Math.max(24,map.w*map.h*.001)||result.area>limit)continue;
  let inside=0;for(const p of samples){const x=Math.max(0,Math.min(map.w-1,Math.round(p[0]))),y=Math.max(0,Math.min(map.h-1,Math.round(p[1])));if(result.mask[y*map.w+x])inside++}
  if(inside<samples.length*.7)continue;
  if(candidates.some(r=>Math.abs(r.area-result.area)/Math.max(r.area,result.area)<.08))continue;
  candidates.push({...result,threshold:value,kind:'沿线裁边',coverage:inside/samples.length});
 }
 const panel=compartment(map,samples,{...options,threshold:Math.max(threshold*2,48),kind:options.occupied?'剩余整片':'整片停缝'});
 if(panel.area>=Math.max(24,map.w*map.h*.001)&&panel.area<=allowedArea(map,options)*.72){
  let inside=0;for(const p of samples){const x=Math.max(0,Math.min(map.w-1,Math.round(p[0]))),y=Math.max(0,Math.min(map.h-1,Math.round(p[1])));if(panel.mask[y*map.w+x])inside++}
  if(inside>=samples.length*.7&&!candidates.some(r=>Math.abs(r.area-panel.area)/Math.max(r.area,panel.area)<.08))candidates.push({...panel,coverage:inside/samples.length});
 }
 return candidates;
}
function sampleStroke(points,maxSamples=12){
 if(points.length<2)return points.map(p=>p.slice());const lengths=[0];for(let i=1;i<points.length;i++)lengths.push(lengths[i-1]+Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]));
 const total=lengths.at(-1);if(!total)return[points[0].slice()];const count=Math.max(2,Math.min(maxSamples,Math.ceil(total/12)+1)),sampled=[];let segment=1;
 for(let i=0;i<count;i++){const distance=total*i/(count-1);while(segment<points.length-1&&lengths[segment]<distance)segment++;const a=points[segment-1],b=points[segment],fraction=(distance-lengths[segment-1])/(lengths[segment]-lengths[segment-1]||1);sampled.push([a[0]+(b[0]-a[0])*fraction,a[1]+(b[1]-a[1])*fraction])}
 return sampled;
}
function strokeContours(map,points,options={}){
 const samples=sampleStroke(points,options.maxSamples??12),variants=[];
 for(const bias of [.005,.015,.03]){const paths=[];for(const point of samples){const found=radial(map,point,{...options,bias});if(found)paths.push(found.path)}if(paths.length)variants.push({bias,paths})}
 return variants;
}
function linearize(map,paths,options={}){
 const {w,h,edge}=map,radius=options.radius??4;
 function sample(x,y){if(x<1||y<1||x>=w-2||y>=h-2)return 0;const xx=Math.floor(x),yy=Math.floor(y),fx=x-xx,fy=y-yy,i=yy*w+xx;return (edge[i]*(1-fx)+edge[i+1]*fx)*(1-fy)+(edge[i+w]*(1-fx)+edge[i+w+1]*fx)*fy}
 function locked(p){if(!options.barriers)return false;for(let y=Math.max(0,Math.floor(p[1]-radius));y<=Math.min(h-1,Math.ceil(p[1]+radius));y++)for(let x=Math.max(0,Math.floor(p[0]-radius));x<=Math.min(w-1,Math.ceil(p[0]+radius));x++)if(options.barriers[y*w+x])return true;return false}
 function area(path){let sum=0;path.forEach((a,i)=>{const b=path[(i+1)%path.length];sum+=a[0]*b[1]-a[1]*b[0]});return sum/2}
 function simple(path){
  const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
  for(let i=0;i<path.length;i++)for(let j=i+2;j<path.length;j++){if(i===0&&j===path.length-1)continue;const a=path[i],b=path[(i+1)%path.length],c=path[j],d=path[(j+1)%path.length];if(cross(a,b,c)*cross(a,b,d)<-1e-6&&cross(c,d,a)*cross(c,d,b)<-1e-6)return false}return true;
 }
 return paths.map(path=>{
  if(path.length<3||path.some(p=>p.length!==2))return path.map(p=>p.slice());
  const fixed=path.map(locked),lines=path.map((a,i)=>{
   const b=path[(i+1)%path.length],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);
   if(length<18||fixed[i]||fixed[(i+1)%path.length])return[a.slice(),b.slice()];
   const nx=-dy/length,ny=dx/length,count=Math.min(80,Math.max(6,Math.ceil(length/4)));let best=-Infinity,chosen=[a.slice(),b.slice()];
   for(let u=-radius;u<=radius;u+=2)for(let v=-radius;v<=radius;v+=2){let sum=0;
    for(let k=0;k<count;k++){const t=.1+.8*k/(count-1),offset=u*(1-t)+v*t;sum+=Math.sqrt(Math.min(80,sample(a[0]+dx*t+nx*offset,a[1]+dy*t+ny*offset)))}
    const score=sum/count-.035*(Math.abs(u)+Math.abs(v));if(score>best){best=score;chosen=[[a[0]+nx*u,a[1]+ny*u],[b[0]+nx*v,b[1]+ny*v]]}
   }
   return chosen;
  });
  const result=path.map((original,i)=>{
   if(fixed[i])return original.slice();
   const [a,b]=lines[(i+path.length-1)%path.length],[c,d]=lines[i],ux=b[0]-a[0],uy=b[1]-a[1],vx=d[0]-c[0],vy=d[1]-c[1],cross=ux*vy-uy*vx;let q=[(b[0]+c[0])/2,(b[1]+c[1])/2];
   if(Math.abs(cross)>.01){const t=((c[0]-a[0])*vy-(c[1]-a[1])*vx)/cross,p=[a[0]+t*ux,a[1]+t*uy];if(Math.hypot(p[0]-original[0],p[1]-original[1])<=radius*2)q=p}
   return[Math.max(0,Math.min(w,q[0])),Math.max(0,Math.min(h,q[1]))];
  });
  const before=area(path),after=area(result),ratio=after/(before||1);
  return ratio>=.7&&ratio<=1.45&&simple(result)?result:path.map(p=>p.slice());
 });
}
function radial(map,point,options={}){
 // Cyclic edge search in polar coordinates. It closes small gaps using continuity,
 // rather than requiring every boundary pixel to exceed one global threshold.
 const {w,h,edge}=map,[cx,cy]=point,scale=1000/Math.max(w,h),step=Math.max(1,2/scale),first=Math.max(1,5/scale),count=Math.ceil((Math.max(w,h)*.65-first)/step),angles=180;
 if(count<3||cx<first||cy<first||cx>w-first-1||cy>h-first-1)return null;
 const samples=new Float32Array(angles*count),cost=new Float32Array(angles*count),bias=options.bias??.015,lambda=step*scale*.05,barriers=mergeStops(options,w*h);
 for(let a=0;a<angles;a++){
  const theta=a*Math.PI*2/angles,dx=Math.cos(theta),dy=Math.sin(theta);let blocked=false;
  for(let r=0;r<count;r++){
   const radius=first+r*step,x=cx+dx*radius,y=cy+dy*radius,i=a*count+r;
   if(x<1||y<1||x>=w-2||y>=h-2||blocked){cost[i]=Infinity;continue}
   const xx=Math.floor(x),yy=Math.floor(y),fx=x-xx,fy=y-yy,j=yy*w+xx;
   let value=(edge[j]*(1-fx)+edge[j+1]*fx)*(1-fy)+(edge[j+w]*(1-fx)+edge[j+w+1]*fx)*fy;
   if(barriers?.[Math.round(y)*w+Math.round(x)]){value=255;blocked=true}
   samples[i]=value;cost[i]=8/(1+value/4)+bias*radius*scale;
  }
 }
 let distance=new Float32Array(count),next=new Float32Array(count);const back=new Int32Array(angles*3*count),left=new Float32Array(count),indices=new Int32Array(count);
 for(let a=0;a<angles*3;a++){
  let best=Infinity,index=0;
  for(let r=0;r<count;r++){const v=distance[r]-r*lambda;if(v<best){best=v;index=r}left[r]=best+r*lambda;indices[r]=index}
  best=Infinity;index=count-1;
  for(let r=count-1;r>=0;r--){const v=distance[r]+r*lambda;if(v<best){best=v;index=r}const right=best-r*lambda;back[a*count+r]=left[r]<=right?indices[r]:index;next[r]=cost[(a%angles)*count+r]+Math.min(left[r],right)}
  [distance,next]=[next,distance];
 }
 let end=0;for(let r=1;r<count;r++)if(distance[r]<distance[end])end=r;if(!Number.isFinite(distance[end]))return null;
 const selected=new Int32Array(angles);for(let a=angles*3-1;a>=angles*2;a--){selected[a%angles]=end;end=back[a*count+end]}
 if(Math.abs(selected[0]-selected[angles-1])*step>Math.max(4/scale,(first+selected[0]*step)*.2))return null;
 let support=0,good=0;const path=[];
 for(let a=0;a<angles;a++){const radius=first+selected[a]*step,value=samples[a*count+selected[a]],theta=a*Math.PI*2/angles;support+=value;if(value>=4)good++;path.push([cx+Math.cos(theta)*radius,cy+Math.sin(theta)*radius])}
 if(good/angles<.6||support/angles<5)return null;
 // Preserve wrap-around geometry when simplifying a closed contour.
 let far=1,distanceMax=0;for(let i=1;i<path.length;i++){const d=(path[i][0]-path[0][0])**2+(path[i][1]-path[0][1])**2;if(d>distanceMax){distanceMax=d;far=i}}
 const simple=[...simplify(path.slice(0,far+1),1.5/scale).slice(0,-1),...simplify([...path.slice(far),path[0]],1.5/scale).slice(0,-1)];
 return simple.length>=3?{path:simple,support:support/angles,bias}:null;
}
function contours(mask,w,h,tolerance=1.5){
 const links=new Map(),stride=w+1;
 function add(ax,ay,bx,by){const a=ay*stride+ax,b=by*stride+bx;if(!links.has(a))links.set(a,[]);links.get(a).push(b)}
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=y*w+x;if(!mask[i])continue;if(y===0||!mask[i-w])add(x,y,x+1,y);if(x===w-1||!mask[i+1])add(x+1,y,x+1,y+1);if(y===h-1||!mask[i+w])add(x+1,y+1,x,y+1);if(x===0||!mask[i-1])add(x,y+1,x,y)}
 const paths=[];
 while(links.size){const start=links.keys().next().value;let node=start,points=[];
  do{points.push([node%stride,Math.floor(node/stride)]);const next=links.get(node);if(!next)break;const target=next.pop();if(!next.length)links.delete(node);node=target}while(node!==start);
  if(points.length<4)continue;
  let split=1,far=0;for(let i=1;i<points.length;i++){const d=(points[i][0]-points[0][0])**2+(points[i][1]-points[0][1])**2;if(d>far){far=d;split=i}}
  points=[...simplify(points.slice(0,split+1),tolerance).slice(0,-1),...simplify([...points.slice(split),points[0]],tolerance).slice(0,-1)];
  if(points.length>=3)paths.push(points);
 }
 return paths;
}
function magnetic(map,a,b,radius=18){
 const {w,h,edge}=map,x0=Math.max(0,Math.floor(Math.min(a[0],b[0])-radius)),y0=Math.max(0,Math.floor(Math.min(a[1],b[1])-radius)),x1=Math.min(w-1,Math.ceil(Math.max(a[0],b[0])+radius)),y1=Math.min(h-1,Math.ceil(Math.max(a[1],b[1])+radius));
 const ww=x1-x0+1,hh=y1-y0+1;if(ww<=0||hh<=0)return[a.slice(),b.slice()];
 const index=p=>(Math.max(y0,Math.min(y1,Math.round(p[1])))-y0)*ww+Math.max(x0,Math.min(x1,Math.round(p[0])))-x0;
 const start=index(a),end=index(b),distance=new Float32Array(ww*hh).fill(Infinity),previous=new Int32Array(ww*hh).fill(-1),heap=[];
 function push(item){heap.push(item);let i=heap.length-1;while(i){const parent=(i-1)>>1;if(heap[parent][0]<=item[0])break;heap[i]=heap[parent];i=parent}heap[i]=item}
 function pop(){const first=heap[0],last=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let c=i*2+1;if(c+1<heap.length&&heap[c+1][0]<heap[c][0])c++;if(heap[c][0]>=last[0])break;heap[i]=heap[c];i=c}heap[i]=last}return first}
 distance[start]=0;push([0,start]);const vx=b[0]-a[0],vy=b[1]-a[1],len=Math.hypot(vx,vy)||1;
 while(heap.length){const[cost,i]=pop();if(cost>distance[i]+.0001)continue;if(i===end)break;const x=i%ww,y=Math.floor(i/ww);
  for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){if((!dx&&!dy)||x+dx<0||x+dx>=ww||y+dy<0||y+dy>=hh)continue;
   const xx=x+dx+x0,yy=y+dy+y0,deviation=Math.abs(vx*(yy-a[1])-vy*(xx-a[0]))/len;if(deviation>radius)continue;
   const j=(y+dy)*ww+x+dx,value=cost+Math.hypot(dx,dy)*(1+8/(1+(edge[yy*w+xx]||0)/8)+.4*deviation);
   if(value<distance[j]){distance[j]=value;previous[j]=i;push([distance[j],j])}
  }
 }
 if(previous[end]<0)return[a.slice(),b.slice()];
 const points=[];for(let i=end;i>=0;i=previous[i]){points.push([i%ww+x0,Math.floor(i/ww)+y0]);if(i===start)break}points.reverse();points[0]=a.slice();points[points.length-1]=b.slice();return simplify(points,1.2);
}
const api={build,region,regionFromSeeds,remainingPanel,compartment,visibleSeam,panelRegion,seamWall,closedRegion,component,regions,radial,sampleStroke,strokeRegions,strokeContours,linearize,contours,magnetic,simplify,choiceStats,growCore,axisPoints};if(typeof module!=='undefined')module.exports=api;else root.SeamGeometry=api;
})(globalThis);





