// Observatory stations; Godot handles 3D and Python owns every scientific result.
export function initObservatory(api){
 const $=id=>document.getElementById(id),frame=$('labFrame');
 let active='',trial=0,stage=0,busy=false,serial=0,loaded=false,catalogues=[];
 const pause=ms=>new Promise(r=>setTimeout(r,ms));
 function status(s){$('labStatus').textContent=s}
 function evidence(q){$('labEvidence').textContent=JSON.stringify(q,null,2)}
 function show(name){active=name;serial++;busy=false;for(const n of ['Orbit','Atlas','Image','Research'])$('lab'+n+'Panel').hidden=n.toLowerCase()!==name;$('labWorld').hidden=!['orbit','atlas'].includes(name);if($('labWorld').hidden&&loaded){frame.removeAttribute('src');loaded=false}status('Station ready.');evidence({})}
 async function scene(args){if(!loaded){frame.src='/godot/index.html?embedded=1';loaded=true}const token=++serial;let sent=false;
  for(let i=0;i<300;i++){if(token!==serial)return null;
   try{const w=frame.contentWindow;if(!sent&&w.possiblyGodotCommand&&w.possiblyGodotState&&!w.possiblyGodotBusy){w.possiblyLabResult='';w.possiblyGodotCommand(...args);sent=true}
    if(sent&&w.possiblyLabResult&&!w.possiblyGodotBusy){const q=JSON.parse(w.possiblyLabResult);if(q.error)throw Error(q.error);return q}
   }catch(e){if(sent&&e.message)throw e}
   await pause(250)
  }throw Error('Godot station did not respond.');
 }
 async function run(fn){if(busy)return;busy=true;const name=active;status('Computing…');try{await fn()}catch(e){if(name===active)status(e.message)}finally{if(name===active)busy=false}}
 async function orbit(){await run(async()=>{const q=await scene(['orbit_lab',$('labEcc').value]);if(!q||active!=='orbit')return;status('One orbit · '+q.samples+' calculated positions · energy drift '+q.energy_drift.toExponential(2));evidence(q)})}
 async function images(next){await run(async()=>{stage=next;const q=await api('game/image-experiment',{trial,stage});if(active!=='image')return;$('labObservation').src=q.observation;const out=$('labImages');out.replaceChildren();for(const c of q.candidates){const tile=document.createElement('div');const img=document.createElement('img');img.src=c.image;img.alt='Compatible candidate '+c.id;img.style.cssText='width:96px;image-rendering:pixelated;display:block';const caption=document.createElement('small');caption.textContent=(c.weight*100).toFixed(1)+'% conditional weight';tile.append(img,caption);out.append(tile)}status(q.admitted+' compatible pictures out of '+q.universe+' · '+q.known_pixels+' exact pixels');evidence({...q,observation:undefined,candidates:q.candidates.map(({image,...rest})=>rest)})})}
 async function atlas(){await run(async()=>{const key=$('labLayer').value;if(!key)throw Error('No catalogue bundle is configured.');const index=Number($('labRecord').value);const q=await scene(['atlas_lab',key,index]);if(!q||active!=='atlas')return;status(q.title+' · '+q.rows+' source records · '+q.displayed+' visualized');$('labAtlasNote').textContent=q.limitations+' '+q.interpretation;const list=$('labIntervals');list.replaceChildren();if(q.intervals.length){const max=Math.max(...q.intervals.map(r=>r.max),1);for(const r of q.intervals.slice(0,60)){const row=document.createElement('div');row.style.cssText='display:grid;grid-template-columns:160px 1fr;align-items:center;gap:8px;margin:5px 0';const title=document.createElement('span');title.textContent=r.label;const track=document.createElement('div');track.style.cssText='height:12px;background:#24394c;position:relative';const bar=document.createElement('div');bar.style.cssText='position:absolute;height:100%;background:#72dfc5;left:'+(100*r.min/max)+'%;width:'+Math.max(.3,100*(r.max-r.min)/max)+'%';bar.title=r.min+'–'+r.max+' Ma';track.append(bar);row.append(title,track);list.append(row)}}evidence({...q,points:undefined,intervals:undefined})})}
 $('labOrbit').onclick=()=>{show('orbit');orbit()};
 $('labOrbitRun').onclick=orbit;
 $('labImage').onclick=()=>{show('image');images(0)};
 $('labAtlas').onclick=async()=>{show('atlas');try{const q=await api('game/missions');catalogues=q.catalogues;const sel=$('labLayer');sel.replaceChildren();for(const c of catalogues){const o=document.createElement('option');o.value=c.key;o.textContent=c.title+' ('+c.rows+')';sel.append(o)}$('labRecord').value=0;if(catalogues.length){$('labRecord').max=catalogues[0].rows-1;await atlas()}else status('No catalogue bundle provisioned on this host. The original research is retained.')}catch(e){status(e.message)}};
 $('labLayer').onchange=()=>{$('labRecord').value=0;$('labRecord').max=(catalogues.find(c=>c.key===$('labLayer').value)?.rows??1)-1;atlas()};
 $('labAtlasRun').onclick=atlas;
 $('labNextTrial').onclick=()=>{if(!busy){trial=(trial+1)%6;images(0)}};
 for(const b of document.querySelectorAll('[data-imagestage]'))b.onclick=()=>images(Number(b.dataset.imagestage));
 for(const b of document.querySelectorAll('[data-labcamera]'))b.onclick=()=>{try{frame.contentWindow.possiblyGodotCommand?.('camera',b.dataset.labcamera)}catch{}};
 $('labResearch').onclick=async()=>{show('research');try{const q=await api('game/research');const root=$('labJobs');root.replaceChildren();for(const job of q.jobs){const b=document.createElement('button');b.textContent=job.title+(q.runner_configured?'':' · source workflow');b.onclick=async()=>{if(!q.runner_configured){window.open(job.url,'_blank','noopener');return}await run(async()=>{const ticket=await api('game/research/run',{job:job.id});$('labJobStatus').textContent='Submitted '+job.title;for(let i=0;i<180;i++){await pause(5000);const r=await api('game/research/status/'+job.id+'/'+ticket.request_id);if(active!=='research')return;$('labJobStatus').textContent=r.status+(r.conclusion?' · '+r.conclusion:'');if(r.url){$('labJobLink').hidden=false;$('labJobLink').href=r.url}if(r.status==='completed'){evidence(r);return}}throw Error('Runner polling timed out')})};root.append(b)}status(q.runner_configured?'Research runner connected.':'Research workflows available; runner credential not configured.')}catch(e){status(e.message)}};
 document.addEventListener('possibly-tab',e=>{if(e.detail!=='observatory'){serial++;active='';busy=false;if(loaded){frame.removeAttribute('src');loaded=false}$('labWorld').hidden=true;for(const n of ['Orbit','Atlas','Image','Research'])$('lab'+n+'Panel').hidden=true}});
}
