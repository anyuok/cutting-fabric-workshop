(function(root){
'use strict';
function add(state,points,remove){
 const next={positive:state.positive.map(p=>p.slice()),negative:state.negative.map(p=>p.slice())};
 const key=remove?'negative':'positive',other=remove?'positive':'negative';
 for(const point of points){
  next[other]=next[other].filter(p=>Math.hypot(p[0]-point[0],p[1]-point[1])>5);
  if(!next[key].some(p=>Math.hypot(p[0]-point[0],p[1]-point[1])<=5))next[key].push(point.slice());
 }
 if(next.positive.length+next.negative.length>64)throw Error('提示已达到64处，请撤销多余提示或开始新选区');
 return next;
}
function satisfied(rgba,w,h,state){
 const on=([x,y])=>x>=0&&y>=0&&x<w&&y<h&&rgba[(Math.min(h-1,Math.round(y))*w+Math.min(w-1,Math.round(x)))*4]>127;
 return state.positive.every(on)&&state.negative.every(p=>!on(p));
}
const api={add,satisfied};if(typeof module!=='undefined')module.exports=api;else root.JointPrompts=api;
})(globalThis);
