(function(root){
'use strict';
const pen=typeof module!=='undefined'?require('./pen.js'):root;
function validNodes(nodes,w,h){return Array.isArray(nodes)&&nodes.length>=3&&nodes.length<=512&&nodes.every(n=>Array.isArray(n)&&[2,6].includes(n.length)&&n.every((v,i)=>Number.isFinite(v)&&v>=0&&v<=(i%2?h:w)))}
function flatten(nodes){
 const lengths=nodes.map((a,i)=>{const b=nodes[(i+1)%nodes.length],q=[a[4]??a[0],a[5]??a[1]],r=[b[2]??b[0],b[3]??b[1]];return Math.hypot(q[0]-a[0],q[1]-a[1])+Math.hypot(r[0]-q[0],r[1]-q[1])+Math.hypot(b[0]-r[0],b[1]-r[1])});
 const spacing=Math.max(2,lengths.reduce((s,v)=>s+v,0)/Math.max(1,480-nodes.length)),out=[];
 nodes.forEach((a,i)=>{const b=nodes[(i+1)%nodes.length],dx=b[0]-a[0],dy=b[1]-a[1];
  const onLine=(x,y)=>dx===0&&dy===0?Math.hypot(x-a[0],y-a[1])<1e-6:Math.abs((x-a[0])*dy-(y-a[1])*dx)<1e-6&&(x-a[0])*dx+(y-a[1])*dy>=0&&(x-a[0])*dx+(y-a[1])*dy<=dx*dx+dy*dy;
  const straight=onLine(a[4]??a[0],a[5]??a[1])&&onLine(b[2]??b[0],b[3]??b[1]),count=straight?1:Math.max(2,Math.ceil(lengths[i]/spacing));
  for(let k=0;k<count;k++)out.push(k?pen.pointOnSegment(a,b,k/count):a.slice(0,2));
 });return out;
}
function nearest(nodes,p){
 let best=null;
 nodes.forEach((a,index)=>{const b=nodes[(index+1)%nodes.length],distance=t=>{const q=pen.pointOnSegment(a,b,t);return(q[0]-p[0])**2+(q[1]-p[1])**2};let sample=0;
  for(let k=1;k<=24;k++)if(distance(k/24)<distance(sample/24))sample=k;
  let lo=Math.max(0,(sample-1)/24),hi=Math.min(1,(sample+1)/24);
  for(let k=0;k<18;k++){const t0=(lo*2+hi)/3,t1=(lo+hi*2)/3;if(distance(t0)<distance(t1))hi=t1;else lo=t0}
  const t=(lo+hi)/2,d=Math.sqrt(distance(t));if(!best||d<best.distance)best={index,t,distance:d};
 });return best;
}
const api={validNodes,flatten,nearest};if(typeof module!=='undefined')module.exports=api;else root.RangeEditGeometry=api;
})(globalThis);
