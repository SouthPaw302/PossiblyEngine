// Owner-authored, deterministic display-only PBR detail maps; no external assets or data.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const n=Number(process.env.POSSIBLY_TEXTURE_SIZE||2048);
if(![512,1024,2048].includes(n))throw Error('texture resolution must be 512, 1024 or 2048');
const crcTable=Uint32Array.from({length:256},(_,i)=>{let c=i;for(let j=0;j<8;j++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0});
function chunk(type,data){const tag=Buffer.from(type);const h=Buffer.alloc(8);h.writeUInt32BE(data.length);tag.copy(h,4);let crc=0xffffffff;for(const b of tag)crc=crcTable[(crc^b)&255]^(crc>>>8);for(const b of data)crc=crcTable[(crc^b)&255]^(crc>>>8);const tail=Buffer.alloc(4);tail.writeUInt32BE((crc^0xffffffff)>>>0);return Buffer.concat([h,data,tail])}
function png(data,channels){const ih=Buffer.alloc(13);ih.writeUInt32BE(n);ih.writeUInt32BE(n,4);ih[8]=8;ih[9]=channels===1?0:2;const raw=Buffer.alloc((n*channels+1)*n);for(let y=0;y<n;y++)data.copy(raw,y*(n*channels+1)+1,y*n*channels,(y+1)*n*channels);return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',ih),chunk('IDAT',deflateSync(raw,{level:6})),chunk('IEND',Buffer.alloc(0))])}
function hash(x,y,seed){let v=Math.imul(x+seed,374761393)^Math.imul(y+seed*7,668265263);v=Math.imul(v^(v>>>13),1274126177);return ((v^(v>>>16))>>>0)/4294967295}
function noise(x,y,period,seed){const a=Math.floor(x),b=Math.floor(y);let u=x-a,v=y-b;u=u*u*(3-2*u);v=v*v*(3-2*v);const p=(x,y)=>hash((x%period+period)%period,(y%period+period)%period,seed);return (p(a,b)*(1-u)+p(a+1,b)*u)*(1-v)+(p(a,b+1)*(1-u)+p(a+1,b+1)*u)*v}
const h=new Float32Array(n*n);
for(let y=0;y<n;y++)for(let x=0;x<n;x++){let v=0,amp=.5;for(const p of [8,16,32,64,128,256]){v+=noise(x/n*p,y/n*p,p,9127+p)*amp;amp*=.5}h[y*n+x]=v}
const albedo=Buffer.alloc(n*n*3),normal=Buffer.alloc(n*n*3),rough=Buffer.alloc(n*n);
const enc=v=>Math.max(0,Math.min(255,Math.round(v)));
const at=(x,y)=>h[((y+n)%n)*n+(x+n)%n];
for(let y=0;y<n;y++)for(let x=0;x<n;x++){const i=y*n+x,v=h[i],micro=hash(x,y,672);const g=enc(184+v*65+(micro-.5)*12);albedo[i*3]=g;albedo[i*3+1]=enc(g*.975);albedo[i*3+2]=enc(g*.94);const dx=(at(x-1,y)-at(x+1,y))*n*.025,dy=(at(x,y-1)-at(x,y+1))*n*.025;const len=Math.hypot(dx,dy,1);normal[i*3]=enc((dx/len*.5+.5)*255);normal[i*3+1]=enc((dy/len*.5+.5)*255);normal[i*3+2]=enc((1/len*.5+.5)*255);rough[i]=enc(205+v*45)}
const files={'terrain-albedo.png':png(albedo,3),'terrain-normal.png':png(normal,3),'terrain-roughness.png':png(rough,1)};
const manifest={schema:'possibly.render-media.v1',origin:'owner-authored procedural presentation only',resolution:[n,n],seed:9127,geometry_modified:false,maps:Object.entries(files).map(([name,b])=>({name,bytes:b.length,sha256:createHash('sha256').update(b).digest('hex')}))};
for(const dest of ['services/web/public/media','navigator/media']){const dir=path.join(root,dest);fs.mkdirSync(dir,{recursive:true});for(const [name,b] of Object.entries(files))fs.writeFileSync(path.join(dir,name),b);fs.writeFileSync(path.join(dir,'manifest.json'),JSON.stringify(manifest,null,2)+'\n')}
console.log(JSON.stringify(manifest));
