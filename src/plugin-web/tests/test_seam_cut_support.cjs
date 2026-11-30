const assert=require('node:assert/strict'),G=require('../app/seam_geometry.js');
const w=500,h=600,rgba=new Uint8ClampedArray(w*h*4);
// A complete outfit with a hood, torso and trousers. Flat cloth does not
// contain vertical seams running from the hood through the chest.
for(let y=0;y<h;y++)for(let x=0;x<w;x++){
 const garment=(y>25&&y<90&&x>205&&x<295)||(y>=90&&y<280&&x>150&&x<350)||(y>=280&&y<570&&((x>170&&x<240)||(x>260&&x<330)));
 const v=garment?240:180;rgba.set([v,v,v,255],(y*w+x)*4);
}
const map=G.build(rgba,w,h);
let invented=0;
for(let y=105;y<245;y++)for(let x=195;x<305;x++)if(map.hang[y*w+x]&&map.edge[y*w+x]<2)invented++;
assert.equal(invented,0,'不得按整套服装比例把帽子端点向上/下延长成没有图像依据的竖线');
console.log('PASS: automatic cuts require local image evidence on a complete outfit');
