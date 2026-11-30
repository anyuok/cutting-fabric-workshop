const assert=require('node:assert/strict'),path=require('node:path'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});try{
 const p=await b.newPage({viewport:{width:1600,height:1050}}),errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:8765/');
 assert(process.env.PSD_AUTO_SOURCE);const importedResponse=p.waitForResponse(r=>r.url().endsWith('/api/psd/import'),{timeout:120000});await p.setInputFiles('#psdRegionsFile',process.env.PSD_AUTO_SOURCE);const imported=await importedResponse;if(!imported.ok())throw Error('PSD import: '+await imported.text());const importedData=await imported.json();assert.equal(importedData.notch_count,14,'Real source should retain 14 ink-capped edge notches');
 await p.waitForFunction(()=>image&&!busy&&importedPsd?.regions.length===14,null,{timeout:120000});
 assert.equal(await p.evaluate(()=>pieces.length),14,'Upload must directly complete all 14 pieces');
 assert.equal(await p.locator('#pieces .piece').count(),14);
 assert(await p.evaluate(()=>pieces.every(x=>x.paths.length&&Number.isInteger(x.sourceLayerIndex))));
 const download=p.waitForEvent('download',{timeout:180000});const reply=p.waitForResponse(r=>r.url().endsWith('/api/psd'),{timeout:180000});await p.click('#psd');const response=await reply;if(!response.ok())throw Error('PSD export: '+await response.text());const output=await download;
 await output.saveAs(path.join(process.env.PSD_VALIDATION_OUTPUT||path.resolve('local_data/validation/2026-11-18-psd-auto'),'all-pieces-original.psd'));
 await p.evaluate(()=>{$('psdRegionList').value=importedPsd.regions[0].id;$('psdRegionList').dispatchEvent(new Event('change'))});await p.waitForFunction(()=>selected===0&&paths.length>0);await p.locator('[data-tool="node"]').first().click();
 const index=await p.evaluate(()=>pieces[0].sourceLayerIndex);await p.evaluate(()=>{moveNode(paths[0][0],paths[0][0][0]+1,paths[0][0][1]);rasterPaths()});
 await p.click('#commit');await p.waitForFunction(()=>selected<0);assert.equal(await p.evaluate(()=>pieces.length),14);assert.equal(await p.evaluate(()=>pieces[0].sourceLayerIndex),index);
 await p.screenshot({path:path.join(process.env.PSD_VALIDATION_OUTPUT||path.resolve('local_data/validation/2026-11-18-psd-auto'),'all-completed-browser.png')});
 assert.deepEqual(errors,[]);console.log('PASS: 14 ink-capped edge notches, upload immediately completes all 14, original-source export without clicking pieces, editable saved piece retains source identity');
 }finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
