const assert=require('node:assert/strict');
const {chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});try{
 const p=await b.newPage({viewport:{width:1500,height:1050}}),errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto('http://127.0.0.1:8765/');
 await p.setInputFiles('#file',process.argv[2]||'local_data/uploads/d31b794f3c2348949fd8e456431f2a8b/image.bin');
 await p.waitForFunction(()=>image&&!busy,null,{timeout:90000});
 const before=await p.evaluate(()=>{const m=seamGeometry();return {w:m.w,h:m.h,chestCut:m.hang[150*m.w+377],rightCut:m.hang[150*m.w+505]}});
 assert.equal(before.chestCut,0,'衣身内部不能存在从帽子端点投影的竖直硬分隔线');
 assert.equal(before.rightCut,0,'右侧也不能把帽子端点投影为衣身边线');
 const selected=await p.evaluate(()=>{
  seamPick([500,220],false);const d=currentPixels().data;
  const on=(x,y)=>d[(y*mask.width+x)*4+3]>127;
  return {body:on(500,220),hood:on(500,40),hem:on(500,380),leftSleeve:on(335,250),rightSleeve:on(665,250),shoulder:on(600,120),trousers:on(500,550)};
 });
 assert(selected.body&&selected.hem,'点衣身要选到衣身及下段');
 assert(!selected.hood&&!selected.leftSleeve&&!selected.rightSleeve&&!selected.trousers,'衣身应沿接缝与帽子、袖子和裤子分开');
 assert(!selected.shoulder,'不能生成跨过插肩缝伸进右肩的尖刺');
 await p.screenshot({path:'reference/current-review/fixed-body.png'});
 const flow=await p.evaluate(async()=>{
  const alpha=(x,y)=>currentPixels().data[(y*mask.width+x)*4+3];
  await $('undo').onclick();const empty=alpha(500,220)===0;
  seamPickStroke([[500,150],[500,260],[500,370]],false);
  const stroke=alpha(500,220)>127&&alpha(500,380)>127&&alpha(500,40)===0&&alpha(600,120)===0;
  seamPick([500,40],false);const both=maskURL(),added=alpha(500,220)>127&&alpha(500,40)>127;
  seamPick([500,40],true);const removed=alpha(500,220)>127&&alpha(500,40)===0;
  await $('undo').onclick();const undone=maskURL()===both;
  return {empty,stroke,added,removed,undone};
 });
 assert.deepEqual(flow,{empty:true,stroke:true,added:true,removed:true,undone:true},'点选、划线、累加、去除及撤销必须一致');
 assert.deepEqual(errors,[]);
 console.log('PASS: real outfit seam isolation, stroke, accumulation, removal and undo',before,flow);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
