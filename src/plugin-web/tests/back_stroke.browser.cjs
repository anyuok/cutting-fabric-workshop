const assert=require('node:assert/strict'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});try{
const p=await b.newPage({viewport:{width:1800,height:1100}});await p.goto('http://127.0.0.1:8765/');await p.evaluate(()=>{jointEnabled=false;jointSyncButton()});await p.setInputFiles('#file','reference/back-hoodie/source.png');await p.waitForFunction(()=>image&&!busy,null,{timeout:90000});await p.click('[data-tool=seamPoint]');
const before=await p.evaluate(()=>maskURL());
const points=[[346,421],[410,465],[480,510],[540,550],[600,590],[655,626]];
const screen=await p.evaluate(points=>{const r=canvas.getBoundingClientRect();return points.map(([x,y])=>[r.left+x*zoom,r.top+y*zoom])},points);
await p.mouse.move(...screen[0]);await p.mouse.down();for(const pt of screen.slice(1))await p.mouse.move(...pt,{steps:6});await p.mouse.up();
const data=await p.evaluate(()=>{const d=currentPixels().data,w=mask.width;const on=(x,y)=>d[(y*w+x)*4+3]>127;let filled=0,total=0;for(let y=350;y<700;y++)for(let x=350;x<650;x++){total++;if(on(x,y))filled++}return {body:on(500,470),hood:on(500,180),left:on(180,450),right:on(820,450),hem:on(500,720),pant:on(500,900),coverage:filled/total,choices:seamChoices.map(c=>({kind:c.kind,area:c.area,score:c.score}))}});
console.log(JSON.stringify(data));await p.screenshot({path:'reference/back-review/stroke-result.png'});
assert.equal(await p.evaluate(()=>maskURL()),before,'不能把低可信的跨片结果自动写入选区');
assert((await p.locator('#status').textContent()).includes('识别不可靠'),'应明确提示本次未识别成功');
console.log('PASS: recorded back stroke is rejected without changing the mask; automatic back-panel acceptance remains unmet');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});

