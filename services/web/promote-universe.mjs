import {existsSync,copyFileSync,renameSync,readdirSync,rmSync} from 'node:fs';
// The Vite output preserves the former dashboard as a secondary workbench.
// Godot's own HTML, WASM and PCK become the root application: no iframe, no wrapper.
if (!existsSync('dist/universe/index.pck')) throw Error('Native universe export missing');
renameSync('dist/index.html','dist/workbench.html');
for(const name of readdirSync('dist/universe'))copyFileSync('dist/universe/'+name,'dist/'+name);
rmSync('dist/universe',{recursive:true,force:true});
console.log('ROOT_GODOT_APPLICATION', 'dist/index.html', 'dist/index.wasm', 'dist/index.pck');
