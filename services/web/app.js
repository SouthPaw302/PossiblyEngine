import { initObservatory } from "./observatory.js";
import { initGame } from "./game.js";
import { initSpaces } from "./spaces.js";
const $=id=>document.getElementById(id);
const showError=e=>{$('error').hidden=false;$('error').textContent=e.message||String(e)};
const clearError=()=>{$('error').hidden=true};
const pretty=x=>JSON.stringify(x,null,2);
async function api(path,data,raw=false){
 const options=data===undefined?{}:{method:'POST',headers:{'Content-Type':raw?'application/octet-stream':'application/json'},body:raw?data:JSON.stringify(data)};
 const r=await fetch('/api/'+path,{...options,cache:'no-store',signal:AbortSignal.timeout(30000)});
 const body=await r.text();let j;try{j=JSON.parse(body)}catch{throw Error('Engine /api/'+path+' returned HTTP '+r.status+' (non-JSON). '+body.slice(0,220)+(r.headers.get('x-vercel-id')?' · Request '+r.headers.get('x-vercel-id'):''))}if(!r.ok)throw Error('HTTP '+r.status+': '+(typeof j.detail==='string'?j.detail:pretty(j.detail||j)));return j;
}
function download(name,data){const u=URL.createObjectURL(new Blob([pretty(data)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
const logs={terrain:[],stellar:[]},filters={};let packet=null,busy=false,artifact=null,points=[],health=null;
try{const saved=JSON.parse(sessionStorage.getItem('possibly-observations-v1')||'{}');for(const d of Object.keys(logs))if(Array.isArray(saved[d])&&saved[d].length<=12)logs[d]=saved[d]}catch{}
function persist(){try{sessionStorage.setItem('possibly-observations-v1',JSON.stringify(logs))}catch{}}
function opt(s,v,t){const o=document.createElement('option');o.value=v;o.textContent=t;s.append(o)}
function setOptions(s,items,selected){s.replaceChildren();for(const [v,t] of items)opt(s,v,t);if(selected!=null&&Array.from(s.options).some(o=>o.value===String(selected)))s.value=String(selected)}
const current=()=>$('domain').value;
const isCat=()=>current().startsWith('catalogue-');
async function refresh({candidate=0,limit=null,observations=null,filter=null}={}){
 if(busy)return;busy=true;clearError();const d=current();$('outcome').textContent='Computing…';
 for(const id of ['observe','full','partial','undo','reset','domain','candidate','history'])$(id).disabled=true;
 try{
 const cat=d.startsWith('catalogue-');const q=cat?await api('catalogue',{key:d.slice(10),candidate,...(filter??filters[d]??{})}):await api('navigate',{domain:d,observations:observations??logs[d],candidate,limit});
 if(cat)filters[d]=filter??filters[d]??{};else{logs[d]=q.observation_log;persist()}
 packet=q;render();
 }catch(e){showError(e);$('outcome').textContent='Request failed; previous evidence retained';if(packet&&packet.domain!==current()){packet=null;$('candidate').replaceChildren();$('history').replaceChildren();$('field').replaceChildren();$('details').textContent='';$('evidence').textContent='';draw()}}
 finally{busy=false;for(const id of ['observe','full','reset','domain','candidate','history'])$(id).disabled=false;$('partial').disabled=isCat();$('undo').disabled=isCat()||!(logs[current()]?.length)}
}
function render(){
 const q=packet,s=q.solver,cat=isCat(),f=$('field').value;
 $('description').textContent=q.description;$('outcome').textContent=s.status.toUpperCase()+' · '+(s.admitted_count??0)+' admitted · '+(s.complete?'complete declared search':'incomplete / no proof');
 $('caption').textContent=cat?'Bounded catalogue; Cartesian points are normalized for display.':q.domain==='terrain'?'32 × 32 procedural grid; cyan markers are observation probes.':'Seven authored stellar markers; not real observations.';
 setOptions($('field'),q.fields.map(f=>[f.name,f.label+' ('+f.unit+')']),f);
 const weights=s.posterior?.weights;
 setOptions($('candidate'),(s.candidates||[]).map((c,i)=>[i,(cat?q.catalogue.labels[i]:q.domain==='terrain'?'Seed '+c.seed:'Star '+(Number(c.index)+1))+(Array.isArray(weights)?' · '+Number(weights[i]).toPrecision(3):'')]),q.selected_index);
 if(q.selected_index==null)$('candidate').selectedIndex=-1;
 setOptions($('history'),q.history.map((h,i)=>[i,(i===0?'Current':'Previous '+i)+' · '+h.note]),0);
 $('evidence').textContent=q.evidence.length?pretty(q.evidence):'No observations. Synthetic possibilities are not measurements.';
 $('details').textContent=pretty({state_id:q.state_id,receipt_id:q.receipt_id,selected:q.selected,proof:s.proof,coverage:s.posterior?.coverage,complete:s.complete,frame:q.frame.body.definition,catalogue:q.catalogue});
 $('opWrap').hidden=!cat;$('kind').disabled=cat;$('sigmaWrap').hidden=cat||$('kind').value!=='stddev';$('observe').textContent=cat?'Apply filter':'Add evidence + solve';$('full').textContent=cat?'Clear filter':'Full search';draw();
}
const canvas=$('view'),ctx=canvas.getContext('2d');
function draw(){
 const w=canvas.width,h=canvas.height;ctx.fillStyle='#081321';ctx.fillRect(0,0,w,h);
 const g=packet?.geometry;if(!g)return;const a=Number($('orbit').value)*Math.PI/180,scale=Number($('zoom').value)/100*(g.terrain?19:27);
 const proj=(x,y,z)=>{const u=x*Math.cos(a)-y*Math.sin(a),v=x*Math.sin(a)+y*Math.cos(a);return [w/2+u*scale,h/2+(v*.56-z*.83)*scale,v+z*.5]};
 const dot=(p,c,r)=>{ctx.beginPath();ctx.arc(p[0],p[1],r,0,Math.PI*2);ctx.fillStyle=c;ctx.fill()};
 if(g.terrain){const t=g.terrain,n=t.size,cells=[];const p=(x,y)=>proj(x-(n-1)/2,y-(n-1)/2,t.heights[y][x]*.14-6);
 for(let y=0;y<n-1;y++)for(let x=0;x<n-1;x++){const ps=[p(x,y),p(x+1,y),p(x+1,y+1),p(x,y+1)];cells.push({ps,depth:ps.reduce((s,p)=>s+p[2],0)/4,z:t.heights[y][x]})}
 cells.sort((a,b)=>a.depth-b.depth);for(const cell of cells){const {ps,z}=cell;ctx.beginPath();ctx.moveTo(ps[0][0],ps[0][1]);for(const p of ps.slice(1))ctx.lineTo(p[0],p[1]);ctx.closePath();ctx.fillStyle='hsl('+(190-z*.95)+' 40% '+(22+z*.49)+'%)';ctx.fill();ctx.strokeStyle='#122b39';ctx.lineWidth=.55;ctx.stroke()}
 for(const [x,y] of t.probes)dot(p(x,y),'#74f5db',6);
 }else{const stars=(g.stars||[]).map(s=>({p:proj(Number(s.x)*2,Number(s.y)*2,Number(s.z)*2),selected:s.selected,admitted:s.admitted,label:s.id}));const pts=(g.points||[]).map(s=>({p:proj(...s.xyz.map(Number)),selected:s.selected,admitted:true,label:s.id}));
 const all=[...stars,...pts].sort((a,b)=>a.p[2]-b.p[2]);for(const s of all){dot(s.p,s.selected?'#ffd27d':s.admitted?'#9dcfff':'#35445a',s.selected?8:4);if(s.selected||stars.length){ctx.fillStyle='#c1d2e7';ctx.font='14px system-ui';ctx.fillText(s.label,s.p[0]+10,s.p[1]-8)}}
 if(!all.length){ctx.fillStyle='#91a6ba';ctx.font='18px system-ui';ctx.textAlign='center';ctx.fillText('No spatial preview available',w/2,h/2);ctx.textAlign='start'}
 }}
for(const id of ['orbit','zoom'])$(id).oninput=draw;
$('domain').onchange=()=>refresh();$('kind').onchange=()=>$('sigmaWrap').hidden=$('kind').value!=='stddev';
$('observe').onclick=()=>{if(!packet||busy)return;const d=current(),value=$('value').value.trim(),field=$('field').value;if(!value||!field)return showError(Error('Enter a value and select a variable'));if(isCat())refresh({filter:{column:field,op:$('op').value,value}});else{if(logs[d].length>=12)return showError(Error('Maximum 12 observations per web session'));const kind=$('kind').value;refresh({observations:[...logs[d],{variable:field,value,kind,sigma:kind==='stddev'?$('sigma').value.trim():null}]})}};
$('full').onclick=()=>refresh(isCat()?{filter:{}}:{});$('partial').onclick=()=>refresh({limit:1});$('undo').onclick=()=>refresh({observations:logs[current()].slice(0,-1)});$('reset').onclick=()=>refresh(isCat()?{filter:{}}:{observations:[]});$('candidate').onchange=()=>refresh({candidate:Number($('candidate').value),limit:packet?.solver?.status==='partial'?1:null});$('history').onchange=()=>{if(!isCat())refresh({observations:logs[current()].slice(0,Math.max(0,logs[current()].length-Number($('history').value)))})};$('export').onclick=()=>{if(packet)download('possibly-state.json',packet)};
const tabs=['spaces','game','observatory','godot','navigator','math','artifact','research'];
let activeTab=null;
function route(tab,{historyMode='push'}={}){
 if(!tabs.includes(tab))tab='spaces';
 if(tab===activeTab)return;
 if(busy&&tab==='godot'){showError(Error('Finish the current scientific request before switching runtimes'));return}
 activeTab=tab;
 if($('advancedNav'))$('advancedNav').open=false;
 for(const s of tabs)$(s).hidden=s!==tab;
 for(const t of document.querySelectorAll('[data-tab]')){const yes=t.dataset.tab===tab;t.classList.toggle('active',yes);t.setAttribute('aria-current',yes?'page':'false')}
 if(historyMode!=='none'){const u=new URL(location.href);u.searchParams.delete('legacy');u.searchParams.set('view',tab);history[historyMode==='replace'?'replaceState':'pushState']({},'',u)}
 if(tab==='godot')$('godotFrame').src='/godot/index.html?embedded=1';
 else if($('godotFrame').hasAttribute('src')){
   $('godotFrame').removeAttribute('src');
   try{const saved=JSON.parse(sessionStorage.getItem('possibly-observations-v1')||'{}');for(const d of Object.keys(logs))if(Array.isArray(saved[d]))logs[d]=saved[d]}catch{}
 }
 if(tab==='navigator')refresh();
 document.dispatchEvent(new CustomEvent('possibly-tab',{detail:tab}));
}
const routeFromUrl=()=>{const p=new URLSearchParams(location.search);return p.get('view')||(p.get('legacy')==='1'?'game':'spaces')};
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>route(b.dataset.tab);
window.addEventListener('popstate',()=>route(routeFromUrl(),{historyMode:'none'}));
initGame(api);initObservatory(api);
initSpaces(api,route);
route(routeFromUrl(),{historyMode:'none'});
$('calculate').onclick=async()=>{clearError();try{const raw=$('params').value.split(',').map(s=>s.trim());if(raw.some(s=>!/^[-+]?\d+$/.test(s)))throw Error('Use comma-separated integers');const j=await api('math',{group:$('operation').value,parameters:raw.map(Number)});$('mathResult').textContent=pretty(j)}catch(e){showError(e)}};
$('solve').onclick=async()=>{clearError();try{$('solverResult').textContent='Solving…';$('solverResult').textContent=pretty(await api('solve',JSON.parse($('solverRequest').value)))}catch(e){$('solverResult').textContent='Request failed';showError(e)}};
function artifactView(){if(!artifact)return;const image=$('artifactImage');image.src=artifact.previews[$('layer').value];image.hidden=false;image.style.width=$('artifactZoom').value+'%';points=[];$('measurement').textContent='Click two points to measure approximate source coordinates from the display preview.'}
function showArtifact(q){artifact=q;$('artifactResult').textContent=pretty({origin:q.origin||'User-supplied image',...q.receipt,preview_note:q.preview_note});setOptions($('layer'),Object.keys(q.previews).map(k=>[k,k]),'original');$('artifactExport').disabled=false;artifactView()}
$('sample').onclick=async()=>{clearError();try{showArtifact(await api('artifact/sample'))}catch(e){showError(e)}};
function uploadReady(){$('analyze').disabled=!health?.artifact_upload_enabled||!$('imageFile').files.length}
$('imageFile').onchange=uploadReady;$('analyze').onclick=async()=>{clearError();try{const f=$('imageFile').files[0];if(!f)throw Error('Select an image');if(f.size>2000000)throw Error('2 MB limit');showArtifact(await api('artifact/analyze',f,true))}catch(e){showError(e)}};
$('layer').onchange=artifactView;$('artifactZoom').oninput=()=>{$('artifactImage').style.width=$('artifactZoom').value+'%';points=[]};
$('artifactImage').onclick=e=>{if(!artifact)return;const r=e.currentTarget.getBoundingClientRect();const p=[(e.clientX-r.left)/r.width*artifact.receipt.width,(e.clientY-r.top)/r.height*artifact.receipt.height];if(points.length===2)points=[];points.push(p);const fmt=p=>p.map(x=>x.toFixed(1)).join(', ');$('measurement').textContent=points.length===1?'A: '+fmt(p):'A: '+fmt(points[0])+' | B: '+fmt(p)+' | distance ≈ '+Math.hypot(p[0]-points[0][0],p[1]-points[0][1]).toFixed(2)+' px | angle ≈ '+(Math.atan2(p[1]-points[0][1],p[0]-points[0][0])*180/Math.PI).toFixed(1)+'°'};
$('artifactExport').onclick=()=>{if(artifact)download('artifact-receipt.json',artifact.receipt)};
(async()=>{try{health=await api('health');$('health').textContent='Engine connected · '+health.status;$('systemStatus').textContent=pretty(health);$('catalogueStatus').textContent=health.catalogues.length?health.catalogues.length+' configured scientific layers':'No catalogue bundle configured; native adapters remain available.';for(const d of health.catalogues)opt($('domain'),'catalogue-'+d.key,d.title);$('imageFile').disabled=!health.artifact_upload_enabled;uploadReady();await refresh()}catch(e){$('health').textContent='Engine unavailable';showError(e)}})();
