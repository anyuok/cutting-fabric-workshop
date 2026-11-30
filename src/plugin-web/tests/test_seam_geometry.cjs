const assert=require('node:assert/strict');
const S=require('../app/seam_geometry.js');
const w=100,h=80,rgba=new Uint8ClampedArray(w*h*4);
for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,v=x===10||x===49||x===89||y===10||y===69?35:220;rgba.set([v,v,v,255],i)}
const map=S.build(rgba,w,h);
const region=S.region(map,[25,35],20);
assert(region.area>1000&&region.area<2800,'内部点必须停在拼接线');
assert(!region.mask[35*w+70],'不串到另一块');
const contours=S.contours(region.mask,w,h,1);
assert(contours.length&&contours[0].length<=12,'直线区域应生成少量锚点');
const path=S.magnetic(map,[44,15],[44,65],8);
assert(path.some(p=>Math.abs(p[0]-49)<=2),'磁性描边须吸附附近拼接线');
assert.deepEqual(path[0],[44,15]);assert.deepEqual(path.at(-1),[44,65]);
const open=S.region(S.build(new Uint8ClampedArray(w*h*4).fill(220),w,h),[25,35],20);
assert(open.touchesBorder,'开放区域须向界面报告边界不闭合');
console.log('seam geometry: seam isolation, linear anchors, magnetic snap, open-boundary checks passed');
const nick=rgba.slice();for(let y=30;y<36;y++)nick.set([220,220,220,255],(y*w+49)*4);
assert(!S.region(map,[25,35],20).mask[35*w+70],'完整拼接线不得串片');
const broken=rgba.slice();for(let y=18;y<62;y++)broken.set([220,220,220,255],(y*w+49)*4);
const brokenMap=S.build(broken,w,h),barriers=new Uint8Array(w*h);for(let y=16;y<64;y++)barriers[y*w+49]=1;
assert(S.region(brokenMap,[25,35],20).mask[35*w+70],'拼接线大段缺失时仍会串片');
const repaired=S.region(brokenMap,[25,35],20,{barriers});assert(!repaired.mask[35*w+70],'补线应阻止跨缝，且无需圈完整轮廓');
const adaptive=S.regions(map,[25,35],70);assert(adaptive.length&&adaptive.every(r=>!r.touchesBorder),'自动候选必须排除开放区域');
const radial=S.radial(S.build(nick,w,h),[25,35]);assert(radial&&radial.path.length>=3,'断缝附近也应能搜索连续闭合边界');
assert(radial.path.every(p=>p[0]<60),'闭合搜索不得绕到另一整块');
assert.equal(S.radial(S.build(new Uint8ClampedArray(w*h*4).fill(220),w,h),[25,35]),null,'无图像边线时不可伪造闭合裁片');
const stroke=S.sampleStroke([[10,10],[10,40],[70,40]],6);assert.equal(stroke.length,6);assert.deepEqual(stroke[0],[10,10]);assert.deepEqual(stroke.at(-1),[70,40]);assert(stroke.some(p=>p[0]===10&&p[1]>10),'弯曲内部线应按弧长采样，不可只连接两端');
const expanded=S.strokeContours(map,[[25,25],[25,45]],{maxSamples:4});assert(expanded.length&&expanded[0].paths.length>=2,'内部划线须生成多处图像边线轮廓，不能仅作为像素笔刷');
const rough=[[13,13],[46,13],[46,66],[13,66]],linear=S.linearize(map,[rough])[0];
assert(linear[0][0]<rough[0][0]&&linear[0][1]<rough[0][1]&&linear[2][0]>rough[2][0],'长直线须向附近实际接缝修正');
const curved=rough.map(p=>[...p,...p,...p]);assert.deepEqual(S.linearize(map,[curved]),[curved],'不得丢弃手工贝塞尔手柄');
const locked=new Uint8Array(w*h);for(let y=5;y<75;y++)locked[y*w+13]=1;const protectedPath=S.linearize(map,[rough],{barriers:locked})[0];assert.deepEqual(protectedPath[0],rough[0],'人工补缝旁的定位点必须保留');
const nearby={w:100,h:80,edge:new Float32Array(100*80)};for(let x=0;x<100;x++){nearby.edge[40*100+x]=8;nearby.edge[48*100+x]=80}const guided=S.magnetic(nearby,[10,40],[90,40],8);assert(guided.every(p=>Math.abs(p[1]-40)<=2),'少量拐点定位后，不应跳到旁边更深的平行褶皱');
const long=new Uint8ClampedArray(220*70*4);for(let y=0;y<70;y++)for(let x=0;x<220;x++){const inside=x>=18&&x<=200&&y>=18&&y<=50,i=(y*220+x)*4;long.set(inside?[210,210,210,255]:[40,40,40,255],i)}
const longMap=S.build(long,220,70),axis=S.axisPoints(longMap,[110,34]);
assert(axis&&axis.length>=3,'细长部位应从内部点得到长轴采样');
assert(Math.max(...axis.map(p=>p[0]))-Math.min(...axis.map(p=>p[0]))>80,'长轴采样须沿衣片长度展开，不能挤在点击附近');
const split=long.slice();for(let y=0;y<70;y++)split.set([30,30,30,255],(y*220+110)*4);
const left=S.growCore(S.build(split,220,70),[60,34]);assert(left&&!left.mask[34*220+150],'颜色/边线核心不得穿过中间拼接线');
const tight=new Uint8Array(100*80),loose=new Uint8Array(100*80);
for(let y=12;y<68;y++)for(let x=12;x<48;x++)tight[y*100+x]=1;
for(let y=12;y<68;y++)for(let x=12;x<88;x++)loose[y*100+x]=1;
assert(S.choiceStats(map,tight).score>S.choiceStats(map,loose).score,'图像打分应偏好贴合拼接线的区域，而不是吞掉邻片');
const rw=160,rh=130,rib=new Uint8ClampedArray(rw*rh*4);
for(let y=0;y<rh;y++)for(let x=0;x<rw;x++){
 const hood=y>=10&&y<52&&x>=42&&x<=118,body=y>=52&&y<118&&x>=28&&x<=132,i=(y*rw+x)*4;
 let v=28;if(hood||body)v=208+(x%4<2?20:-16);if(Math.abs(y-52)<=1&&x>=40&&x<=120)v=72;rib.set([v,v,v,255],i);
}
const ribMap=S.build(rib,rw,rh),hood=S.region(ribMap,[80,30],18);
assert(hood.mask[30*rw+80],'罗纹帽子内部应能点中');
assert(!hood.mask[90*rw+80],'点帽子不得沿罗纹漏到衣身');
assert(hood.area>400&&hood.area<rw*rh*.28,'帽子选区应是整块裁片，而不是竖条碎块');
const occupied=new Uint8Array(w*h);for(let y=11;y<69;y++)for(let x=11;x<49;x++)occupied[y*w+x]=1;
const next=S.region(map,[70,35],28,{barriers:occupied});
assert(next.mask[35*w+70],'点下一块应能扩满该片');
assert(!next.mask[35*w+25],'已选裁片必须挡住后续点选，不能再拼碎块');
const sw=240,sh=190,hoodie=new Uint8ClampedArray(sw*sh*4);
for(let y=0;y<sh;y++)for(let x=0;x<sw;x++){
 const i=(y*sw+x)*4,body=x>=78&&x<=162&&y>=46&&y<=158,hoodPart=x>=98&&x<=142&&y>=14&&y<=46;
 const left=x>=20&&x<=80&&y>=52&&y<=148,right=x>=160&&x<=220&&y>=52&&y<=148;
 const pipeL=x>=74&&x<=82&&y>=54&&y<=146,pipeR=x>=158&&x<=166&&y>=54&&y<=146;
 let r=18,g=18,b=22;
 if(body||hoodPart){r=188+(x%4<2?16:-12);g=174+(x%4<2?10:-8);b=228}
 if(left||right){r=g=b=232+(y%6<2?18:-16)}
 if(pipeL||pipeR){r=g=b=242}
 if(Math.abs(y-46)<=1&&x>=96&&x<=144){r=g=b=78}
 hoodie.set([r,g,b,255],i);
}
const hmap=S.build(hoodie,sw,sh),occ=new Uint8Array(sw*sh);
for(let y=0;y<sh;y++)for(let x=0;x<sw;x++)if((x>=78&&x<=162&&y>=46&&y<=158)||(x>=98&&x<=142&&y>=14&&y<=46))occ[y*sw+x]=1;
const sleeveCands=S.regions(hmap,[42,100],24,{barriers:occ,occupied:occ});
assert(sleeveCands.length,'帽身已选后点袖子应给出候选');
const ranked=sleeveCands.map(c=>{
 const kind=c.kind||'',stats=S.choiceStats(hmap,c.mask,{seed:[42,100]});let score=stats.score;
 if(kind.includes('剩余'))score*=.65+Math.min(1.15,(stats.compact||0)*2.4);else if(kind.includes('裁边'))score*=1.14;
 return{c,score};
}).sort((a,b)=>b.score-a.score);
const sleeve=ranked[0].c;
assert(sleeve.mask[100*sw+42],'袖子点击处应选中');
assert(sleeve.mask[70*sw+42]&&sleeve.mask[130*sw+42],'整只袖应上下连通，不能只是罗纹碎块');
assert(!sleeve.mask[100*sw+120],'不得漏回已选衣身');
assert(!sleeve.mask[100*sw+190],'不得沿滚条串到另一只袖');
assert(sleeve.area>1800,'袖子面积应接近整片');
const sleeveStroke=S.strokeRegions(hmap,[[36,70],[36,120]],24,{barriers:occ,occupied:occ});
assert(sleeveStroke.some(r=>r.mask[100*sw+42]&&r.mask[130*sw+42]&&!r.mask[100*sw+190]),'沿袖内划线也应一次扩满该袖');
const ow=200,oh=150,seamImg=new Uint8ClampedArray(ow*oh*4);
for(let y=0;y<oh;y++)for(let x=0;x<ow;x++){
 const i=(y*ow+x)*4,inside=x>=20&&x<=180&&y>=20&&y<=130,gap=y>=72&&y<=78,line=Math.abs(x-100)<=1&&inside&&!gap;
 const v=line?36:inside?226:24;seamImg.set([v,v,v,255],i);
}
const smap=S.build(seamImg,ow,oh),scands=S.regions(smap,[55,75],24);
assert(scands.length,'明显拼缝图应能点出闭合衣片');
const sbest=scands.map(c=>{
 const kind=c.kind||'',stats=S.choiceStats(smap,c.mask,{seed:[55,75]});let score=stats.score;
 if(kind.includes('明缝')||kind.includes('短断缝'))score*=1.08;else if(kind.includes('裁边'))score*=1.14;
 return{c,score};
}).sort((a,b)=>b.score-a.score)[0].c;
assert(sbest.mask[75*ow+55],'点左侧应选中该片');
assert(sbest.mask[75*ow+40]&&sbest.mask[110*ow+55],'整片应扩满，不能停在碎边');
assert(!sbest.mask[75*ow+145],'明显拼缝必须挡住另一侧，不能绕过缺口串片');
const mw=220,mh=160,meitu=new Uint8ClampedArray(mw*mh*4);
for(let y=0;y<mh;y++)for(let x=0;x<mw;x++){
 const i=(y*mw+x)*4,inside=x>=18&&x<=200&&y>=18&&y<=142,gap=y>=76&&y<=82,line=Math.abs(x-110)<=1&&inside&&!gap;
 const v=line?32:inside?230:20;meitu.set([v,v,v,255],i);
}
const mmap=S.build(meitu,mw,mh),scope=new Uint8Array(mw*mh),walls=new Uint8Array(mw*mh);
for(let y=0;y<mh;y++)for(let x=0;x<mw;x++){const on=x>=18&&x<=200&&y>=18&&y<=142;if(on)scope[y*mw+x]=1;else walls[y*mw+x]=1}
const removed=S.regions(mmap,[60,50],24,{scope,barriers:walls});
assert(removed.length,'整件范围内点左侧应给出去除候选');
function rankPanel(map,cands,seed){return cands.map(c=>{
 const kind=c.kind||'',stats=S.choiceStats(map,c.mask,{seed});let score=stats.score;
 if(kind.includes('整片')||kind.includes('剩余')||kind.includes('颜色'))score=Math.log(1+stats.area)*(.45+Math.min(1.6,(stats.compact||0)*3.2))/(1+Math.max(0,stats.area/(map.w*map.h)-.5)*10)*(0.75+Math.min(1.1,(stats.boundary+2)/18));
 else if(kind.includes('明缝')||kind.includes('短断缝'))score*=1.12;else if(kind.includes('裁边'))score*=1.14;
 return{c,score};
}).sort((a,b)=>b.score-a.score)[0].c}
const leftPanel=rankPanel(mmap,removed,[60,50]);
assert(leftPanel.mask[50*mw+60],'去除应选中点中的左片');
assert(leftPanel.mask[40*mw+60]&&leftPanel.mask[120*mw+60],'左片应沿拼缝扩满，不能只去一小块');
assert(!leftPanel.mask[50*mw+160],'不得越过明显拼缝把右片一起去掉');
assert(leftPanel.mask[50*mw+108]||leftPanel.mask[50*mw+107],'切边应贴到拼缝上，不能缩在片内');
const kept=rankPanel(mmap,S.regions(mmap,[60,50],24,{barriers:walls}),[60,50]);
assert(kept.mask[50*mw+60]&&!kept.mask[50*mw+160],'保留同样必须停在拼缝');
const hoodBody=new Uint8ClampedArray(mw*mh*4);
for(let y=0;y<mh;y++)for(let x=0;x<mw;x++){
 const i=(y*mw+x)*4,hood=x>=70&&x<=150&&y>=16&&y<=58,body=x>=50&&x<=170&&y>=58&&y<=140;
 let v=22;if(hood||body)v=226+(x%3===0?10:-8);if(Math.abs(y-58)<=1&&x>=68&&x<=152)v=48;
 hoodBody.set([v,v,v,255],i);
}
const hb=S.build(hoodBody,mw,mh),whole=new Uint8Array(mw*mh),hbWalls=new Uint8Array(mw*mh);
for(let y=0;y<mh;y++)for(let x=0;x<mw;x++){
 const on=(x>=70&&x<=150&&y>=16&&y<=58)||(x>=50&&x<=170&&y>=58&&y<=140);
 if(on)whole[y*mw+x]=1;else hbWalls[y*mw+x]=1;
}
const hoodOff=rankPanel(hb,S.regions(hb,[110,36],24,{scope:whole,barriers:hbWalls}),[110,36]);
assert(hoodOff.mask[36*mw+110],'点帽子应去掉帽子');
assert(!hoodOff.mask[100*mw+110],'不得把衣身一起去掉');
console.log('meitu-style keep/remove along a visible seam passed');
const bw=200,bh=150,ribDrop=new Uint8ClampedArray(bw*bh*4);
for(let y=0;y<bh;y++)for(let x=0;x<bw;x++){
 const i=(y*bw+x)*4,body=x>=70&&x<=130&&y>=30&&y<=125,sleeve=x>=20&&x<70&&y>=40&&y<=115;
 const crease=Math.abs((x-70)+(y-40)*0.15)<=1.2&&y>=40&&y<=110;
 let v=18;if(body)v=210+(x%5<2?18:-14);if(sleeve)v=206+((x+y)%6<2?16:-12);if(crease)v=70;
 ribDrop.set([v,v,v,255],i);
}
const rd=S.build(ribDrop,bw,bh),rdWalls=new Uint8Array(bw*bh);
for(let y=0;y<bh;y++)for(let x=0;x<bw;x++)if(!(x>=20&&x<=130&&y>=30&&y<=125))rdWalls[y*bw+x]=1;
const bodyPanel=rankPanel(rd,S.regions(rd,[100,80],24,{barriers:rdWalls}),[100,80]);
assert(bodyPanel.mask[80*bw+100],'罗纹衣身应能点中');
assert(!bodyPanel.mask[80*bw+40],'不得沿罗纹谷漏进袖子');
assert(bodyPanel.mask[80*bw+68]||bodyPanel.mask[80*bw+72],'切边应贴在袖身交界，不能缩在片内');
let peri=0,flip=0;
for(let y=1;y<bh-1;y++)for(let x=1;x<bw-1;x++){
 const i=y*bw+x;if(!bodyPanel.mask[i])continue;
 if(bodyPanel.mask[i-1]&&bodyPanel.mask[i+1]&&bodyPanel.mask[i-bw]&&bodyPanel.mask[i+bw])continue;
 peri++;
 for(const j of [i-1,i+1,i-bw,i+bw])if(!bodyPanel.mask[j])flip++;
}
assert(peri>20&&flip/peri<3.15,'罗纹上的切边不得呈锯齿');
console.log('ribbed dropped-shoulder panel without sawtooth passed');


