(function(root){
'use strict';
function bounds(points){return[Math.min(...points.map(p=>p[0])),Math.min(...points.map(p=>p[1])),Math.max(...points.map(p=>p[0])),Math.max(...points.map(p=>p[1]))]}
function rectangle(box){return[[box[0],box[1]],[box[2],box[1]],[box[2],box[3]],[box[0],box[3]]]}
function contains(points,p){let inside=false;for(let i=0,j=points.length-1;i<points.length;j=i++){const a=points[j],b=points[i],cross=(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);if(Math.abs(cross)<1e-6&&p[0]>=Math.min(a[0],b[0])&&p[0]<=Math.max(a[0],b[0])&&p[1]>=Math.min(a[1],b[1])&&p[1]<=Math.max(a[1],b[1]))return true;if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside}return inside}
function move(points,dx,dy,w,h){const b=bounds(points);dx=Math.max(-b[0],Math.min(w-b[2],dx));dy=Math.max(-b[1],Math.min(h-b[3],dy));return points.map(p=>[p[0]+dx,p[1]+dy])}
function resize(box,handle,p,w,h){const b=box.slice(),x=Math.max(0,Math.min(w,p[0])),y=Math.max(0,Math.min(h,p[1]));if(handle.includes('w'))b[0]=Math.min(x,b[2]-2);if(handle.includes('e'))b[2]=Math.max(x,b[0]+2);if(handle.includes('n'))b[1]=Math.min(y,b[3]-2);if(handle.includes('s'))b[3]=Math.max(y,b[1]+2);return b}
function valid(points){if(points.length<3||points.length>512||points.some(p=>p.length!==2||!p.every(Number.isFinite)))return false;let area=0;const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);for(let i=0;i<points.length;i++){const a=points[i],b=points[(i+1)%points.length];area+=a[0]*b[1]-a[1]*b[0];for(let j=i+2;j<points.length;j++){if(i===0&&j===points.length-1)continue;const c=points[j],d=points[(j+1)%points.length];if(orient(a,b,c)*orient(a,b,d)<0&&orient(c,d,a)*orient(c,d,b)<0)return false}}return Math.abs(area)>=8}
const api={bounds,rectangle,contains,move,resize,valid};if(typeof module!=='undefined')module.exports=api;else root.RangeGeometry=api;
})(globalThis);
