import {chromium} from 'playwright';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage']});
try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 page.on('console',m=>console.log('standalone',m.type(),m.text()));
 const errors=[]; page.on('pageerror',e=>errors.push(String(e)));
 await page.goto(process.env.BASE_URL||'http://127.0.0.1:4173');
 await page.waitForURL('**/godot/index.html',{timeout:90000});
 await page.waitForFunction(()=>window.possiblyGodotState&&!window.possiblyGodotBusy,{},{timeout:90000});
 assert.equal(page.frames().length,1);
 await page.screenshot({path:'standalone-explorer.png'});
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('PASS_STANDALONE_GODOT_ROOT');
} finally {await browser.close()}
