// API masks are fixtures here: this verifies interaction/state, not model accuracy.
const assert=require('node:assert/strict'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});try{
 const p=await b.newPage({viewport:{width:1600,height:1100}}),errors=[],requests=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:8765/');
 await p.setInputFiles('#file','reference/back-hoodie/source.png');await p.waitForFunction(()=>image&&!busy,null,{timeout:90000});
 const masks=await p.evaluate(()=>{const c=document.createElement('canvas');c.width=c.height=1000;const x=c.getContext('2d');x.fillStyle='black';x.fillRect(0,0,1000,1000);x.fillStyle='white';x.fillRect(300,300,400,600);const valid=c.toDataURL();x.fillRect(0,0,1000,1000);return {valid,invalid:c.toDataURL()}});
 let reject=false,release;await p.route('**/api/segment',async r=>{requests.push(r.request().postDataJSON());if(release)await release;await r.fulfill({json:{index:0,candidates:reject?[{mask:masks.invalid,paths:[],score:1}]:[{mask:masks.invalid,paths:[],score:1},{mask:masks.valid,paths:[[[300,300],[700,300],[700,900],[300,900]]],score:.3}]}})});
 async function click(x,y){const pt=await p.evaluate(([x,y])=>{const r=canvas.getBoundingClientRect();return[r.left+x*zoom,r.top+y*zoom]},[x,y]);await p.mouse.click(...pt);await p.waitForFunction(()=>!busy)}
 await p.click('[data-tool=seamPoint]');await click(500,470);await p.click('[data-tool=seamRemove]');await click(180,450);
 assert.equal(requests.at(-1).positive.length,1);assert.equal(requests.at(-1).negative.length,1);
 assert.equal(await p.evaluate(()=>currentPixels().data[(450*1000+180)*4+3]),0,'应拒绝高分但违反去除提示的结果');
 await p.click('[data-tool=seamPoint]');await click(600,700);assert.equal(requests.at(-1).positive.length,2);assert.equal(requests.at(-1).negative.length,1);
 await p.evaluate(()=>$('undo').onclick());assert.equal(await p.evaluate(()=>jointState.positive.length),1);assert.equal(await p.evaluate(()=>jointState.negative.length),1);
 const before=await p.evaluate(()=>maskURL());reject=true;await p.click('[data-tool=seamRemove]');await click(820,450);assert.equal(await p.evaluate(()=>maskURL()),before);assert((await p.locator('#jointNotice').textContent()).includes('未能同时满足'));
 assert.equal(await p.evaluate(()=>jointState.negative.length),2,'拒绝结果时记住提示，供下一次补点修正');
 await p.evaluate(()=>$('undo').onclick());assert.equal(await p.evaluate(()=>jointState.negative.length),1);
 const savedEvent=p.waitForEvent('download');await p.click('#save');const saved=await savedEvent;await saved.saveAs('reference/keep-remove-review/joint-project.json');
 await p.click('#newSelection');assert.deepEqual(await p.evaluate(()=>jointState),{positive:[],negative:[]});
 await p.setInputFiles('#projectFile','reference/keep-remove-review/joint-project.json');await p.waitForFunction(()=>!busy&&jointState.positive.length===1&&jointState.negative.length===1);
 await p.click('#newSelection');
 let resolve;reject=false;release=new Promise(r=>resolve=r);await p.click('[data-tool=seamPoint]');const pt=await p.evaluate(()=>{const r=canvas.getBoundingClientRect();return[r.left+500*zoom,r.top+470*zoom]});await p.mouse.click(...pt);await p.waitForFunction(()=>busy);assert(await p.locator('#jointNotice').isVisible());assert.equal(await p.locator('#jointNotice').getAttribute('aria-busy'),'true');
 await p.click('[data-tool=seamRemove]');const queued=await p.evaluate(()=>{const r=canvas.getBoundingClientRect();return[r.left+180*zoom,r.top+450*zoom]});await p.mouse.click(...queued);assert.equal(await p.evaluate(()=>jointQueue.length),1,'识别中第二次操作应排队，不能悄悄丢弃');resolve();await p.waitForFunction(()=>!busy&&!jointQueue.length&&jointState.negative.length===1);release=null;
 assert.deepEqual(errors,[]);console.log('PASS: cumulative keep/remove, visible loading, invalid result rejection, undo and new-selection reset');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
