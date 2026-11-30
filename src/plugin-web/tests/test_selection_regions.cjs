const assert=require('node:assert/strict'),G=require('../app/seam_geometry.js');
const w=120,h=100,rgba=new Uint8ClampedArray(w*h*4);
for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4;rgba.set(x<60?[200,40,40,255]:[40,121.5,40,255],i)}
const m=G.build(rgba,w,h);assert(m.edge[50*w+60]>15,'相同灰度的不同颜色也应形成边界');
const mask=new Uint8Array(w*h);for(let y=10;y<70;y++)for(let x=10;x<45;x++)mask[y*w+x]=1;for(let y=10;y<70;y++)for(let x=70;x<100;x++)mask[y*w+x]=1;mask[30*w+25]=0;
const c=G.component(mask,w,h,[20,30]);assert.equal(c.area,35*60-1);assert.equal(c.mask[30*w+25],0);assert.equal(c.mask[30*w+80],0);assert.equal(c.total,65*60-1);
console.log('PASS: color seams and exact selection-component extraction including holes');
