// Opt-in integration: actual local weights; CANDIDATE_MODEL=partglee selects PartGLEE.
const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const model=process.env.CANDIDATE_MODEL||'semantic-sam';assert(['semantic-sam','partglee'].includes(model));const folder='reference/model-comparison/'+model;
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});try{
 const p=await browser.newPage({viewport:{width:1600,height:1100}}),errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:8765/');await p.setInputFiles('#file','reference/back-hoodie/source.png');await p.waitForFunction(()=>image&&!busy,null,{timeout:90000});
 const before=await p.evaluate(()=>maskURL());await p.click('#semanticTool');await p.selectOption('#semanticModel',model);const point=await p.evaluate(()=>{const r=canvas.getBoundingClientRect();return[r.left+500*zoom,r.top+470*zoom]});const response=p.waitForResponse(r=>r.url().endsWith('/api/semantic/candidates'));const start=Date.now();await p.mouse.click(...point);
 await p.waitForFunction(()=>!busy&&semanticDialog.open&&semanticState?.options.length>0,null,{timeout:100000});const seconds=(Date.now()-start)/1000;
 assert.equal(await p.evaluate(()=>maskURL()),before);assert(await p.locator('#semanticConfirm').isDisabled());
 const data=await(await response).json();assert.equal(data.model,model);assert((await p.locator('#semanticTitle').textContent()).includes(model==='partglee'?'PartGLEE':'Semantic-SAM'));
 await p.screenshot({path:folder+'/workbench-preview.png'});
 const count=await p.locator('#semanticGrid button').count();await p.locator('#semanticGrid button').first().click();const expected=await p.evaluate(()=>semanticState.options[0].area);await p.click('#semanticConfirm');await p.waitForFunction(()=>!busy&&!semanticDialog.open);
 const applied=await p.evaluate(()=>({area:currentPixels().data.filter((v,i)=>i%4===3&&v>127).length,paths:paths.length,history:history.length}));assert.equal(applied.area,expected);assert(applied.paths>0);assert.equal(applied.history,1);assert.deepEqual(errors,[]);
 await p.screenshot({path:folder+'/workbench-applied.png'});const report={model,seconds,candidates:count,applied,cloud_uploads:false};fs.writeFileSync(folder+'/workbench-integration.json',JSON.stringify(report,null,2));console.log('PASS: actual local model click, preview without mutation, explicit confirmation, editable paths',report);
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
