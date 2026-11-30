const assert=require('node:assert/strict'),G=require('../app/seam_geometry.js');
const w=160,h=140,edge=new Float32Array(w*h);for(let x=25;x<=125;x++)edge[25*w+x]=edge[110*w+x]=30;for(let y=25;y<=110;y++)edge[y*w+25]=edge[y*w+125]=30;
edge[65*w+125]=edge[66*w+125]=0;
assert(G.region({w,h,edge},[60,60],18).touchesBorder,'原始短断缝会导致泄漏');
const choice=G.closedRegion({w,h,edge},[60,60],18,{gap:2});assert(choice&&!choice.touchesBorder,'连接微小断缝后应闭合');assert(choice.mask[60*w+60]);assert.equal(choice.mask[60*w+140],0);assert(choice.area>7500&&choice.area<9000);
for(let y=55;y<=80;y++)edge[y*w+125]=0;assert.equal(G.closedRegion({w,h,edge},[60,60],18,{gap:2}),null,'大缺口不得凭空补出衣片');
edge.fill(0);assert.equal(G.closedRegion({w,h,edge},[60,60],18,{gap:2}),null,'无边线图不得自动选整图');
console.log('PASS: small seam gaps closed; large gaps and unbounded regions rejected');
