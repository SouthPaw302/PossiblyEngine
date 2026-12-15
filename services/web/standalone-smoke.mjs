import {chromium} from 'playwright';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage']});
try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 page.on('console',m=>console.log('standalone',m.type(),m.text()));
 const errors=[]; page.on('pageerror',e=>errors.push(String(e)));
 await page.goto((process.env.BASE_URL||'http://127.0.0.1:4173')+'/godot/index.html');
 await page.waitForURL('**/godot/index.html',{timeout:90000});
 await page.waitForFunction(()=>window.possiblyGodotState&&!window.possiblyGodotBusy,{},{timeout:90000});
 await page.waitForFunction(()=>window.possiblyExplorerReady&&!window.possiblyGodotBusy,{},{timeout:90000});
 assert.equal(page.frames().length,1);
 const explorer=JSON.parse(await page.evaluate(()=>window.possiblyExplorerReady));
 assert.equal(explorer.station,process.env.EXPECTED_STATION||'lost-star');
 assert(explorer.geometry_nodes>0,JSON.stringify(explorer));
 if(explorer.station.startsWith('atlas:')){
   const layer=JSON.parse(await page.evaluate(()=>window.possiblyLabResult));
   assert.equal(layer.origin,'empirical');
   assert.equal(layer.presentation_profile,'stellar');
   assert(layer.points.every(p=>p.style&&p.style.radius>0));
   assert(layer.points.length>0 && layer.selected.id && layer.source.content_sha256);
   if(explorer.station.includes('gaia-')) {
     assert.equal(layer.source.license,'CC-BY-NC-3.0-IGO');
     const inverse=layer.empirical_inverse;
     assert.equal(inverse.record_id,layer.selected.id);
     assert.equal(inverse.alternatives.length,5);
     for(const a of inverse.alternatives) assert(Math.abs(a.parallax_mas*a.distance_pc-1000)<1e-7);
     assert(layer.lines.some(l=>l.kind==='parallax_one_sigma'));
   }
   await page.evaluate(()=>window.possiblyGodotCommand('explorer_ask','What is the selected record and its distance?'));
   await page.waitForFunction(()=>window.possiblyExplorerGuide,{},{timeout:30000});
   const guide=JSON.parse(await page.evaluate(()=>window.possiblyExplorerGuide));
   assert.equal(guide.record_id,layer.selected.id);
   assert(guide.answer.includes(layer.selected.id) && guide.layer_sha256);
   await page.evaluate(()=>window.possiblyGodotCommand('explorer_tour'));
   await page.waitForFunction(()=>window.possiblyExplorerTour==='started');
   const after=JSON.parse(await page.evaluate(()=>window.possiblyLabResult));
   assert.equal(after.selected.id,layer.selected.id);
   if(layer.rows>1){
     await page.evaluate(()=>window.possiblyGodotCommand("explorer_record",1));
     await page.waitForFunction(()=>!window.possiblyGodotBusy&&JSON.parse(window.possiblyLabResult).selected_index===1,{},{timeout:30000});
     const second=JSON.parse(await page.evaluate(()=>window.possiblyLabResult));
     assert.notEqual(second.selected.id,layer.selected.id);
   }
 } else assert(explorer.status.includes('Synthetic star expedition'));
 if(process.env.NO_SCREENSHOT!=='1') await page.screenshot({path:'standalone-explorer.png'});
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS_STANDALONE_GODOT_ROOT');
} finally {await browser.close()}
