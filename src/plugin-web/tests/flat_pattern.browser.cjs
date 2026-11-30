const assert=require('node:assert/strict'),fs=require('fs'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});try{
 const p=await b.newPage({viewport:{width:1600,height:1050}}),errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:8765/');
 await p.uncheck('#removeBG');
 const response=p.waitForResponse(r=>r.url().endsWith('/api/foreground'));
 await p.setInputFiles('#file','experiments/2026-11-18-flat-pattern/source.png');
 const data=await(await response).json();await p.waitForFunction(()=>image&&!busy&&cutout,null,{timeout:60000});
 assert.equal(data.mode,'flat-pattern');assert.equal(data.region_count,14);assert(await p.isChecked('#removeBG'));
 assert.match(await p.locator('#status').textContent(),/14 块/);
 const stats=await p.evaluate(()=>{const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d');x.drawImage(cutout,0,0);const a=x.getImageData(0,0,c.width,c.height).data;let white=0,clear=0;for(let i=0;i<a.length;i+=4){if(a[i+3]===0)clear++;if(a[i]>250&&a[i+3]===255)white++}return {white,clear,total:a.length/4}});
 assert(stats.clear>stats.total*.15);assert(stats.white>stats.total*.6);
 const download=p.waitForEvent('download');await p.click('#downloadCutout');const d=await download;await d.saveAs('experiments/2026-11-18-flat-pattern/browser-cutout.png');
 await p.screenshot({path:'experiments/2026-11-18-flat-pattern/browser.png'});assert.deepEqual(errors,[]);console.log('PASS real outline mode, 14 filled pieces, background toggle reset, white interior, transparency, PNG export',stats);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
