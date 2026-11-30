// Real local-model regression: the UI must preserve the backend's chosen scale.
// This is not a ground-truth accuracy test for sewing-panel boundaries.
const assert=require('node:assert/strict'),fs=require('node:fs'),{chromium}=require('C:/Users/Administrator/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});try{
 const page=await browser.newPage({viewport:{width:1600,height:1100}}),errors=[];
 page.on('pageerror',error=>errors.push(error.message));await page.goto('http://127.0.0.1:8765/');
 await page.setInputFiles('#file','reference/back-hoodie/source.png');await page.waitForFunction(()=>image&&!busy,null,{timeout:90000});
 const response=page.waitForResponse(r=>r.url().endsWith('/api/segment')&&r.request().method()==='POST');
 await page.evaluate(()=>jointRecognize([[500,470]],false));const data=await(await response).json();
 const result=await page.evaluate(async data=>{
  const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const x=c.getContext('2d');x.drawImage(await bitmap(data.candidates[data.index].mask),0,0);
  const expected=x.getImageData(0,0,c.width,c.height).data,actual=currentPixels().data;let different=0,chosenArea=0,actualArea=0;
  for(let i=0;i<actual.length;i+=4){const a=actual[i+3]>127,b=expected[i]>127;if(a!==b)different++;if(a)actualArea++;if(b)chosenArea++}
  return {different,chosenArea,actualArea,chosenIndex:data.index,modelScores:data.candidates.map(c=>c.score)};
 },data);
 console.log(JSON.stringify(result));
 await page.screenshot({path:'reference/panel-review/model-choice-current.png'});
 assert.equal(result.different,0,'前端必须使用通过提示检查的后端候选，不能按高分换回整衣区域');
 assert.deepEqual(errors,[]);fs.writeFileSync('reference/panel-review/model-choice-fixed.json',JSON.stringify(result,null,2));
 console.log('PASS: real model candidate scale survives frontend selection');
}finally{await browser.close()}})().catch(error=>{console.error(error);process.exit(1)});
