// Player-facing missions consume the original solver and actual Godot WASM.
export function initGame(api) {
 const $=id=>document.getElementById(id);
 const frame=$('gameFrame'), cards=$('missionCards');
 let state=null,missionId=null,history=[],busy=false,chatBusy=false,guideReady=false,guideRunner=false,inspector=false,experiment=false,epoch=0;
 let loaded=false;
 const say=(text,who='guide',sources=[])=>{const p=document.createElement('p');p.className=who;p.textContent=text;for(const path of sources){const a=document.createElement('a');a.href='https://github.com/SouthPaw302/PossiblyEngine/blob/main/'+path;a.target='_blank';a.rel='noopener';a.textContent=path;p.append(document.createElement('br'),a)}$('guideMessages').append(p);$('guideMessages').scrollTop=$('guideMessages').scrollHeight};
 const getGodot=()=>{try{return frame.contentWindow?.possiblyGodotCommand}catch{return null}};
 const command=(...args)=>{const fn=getGodot();if(fn){fn(...args);return true}return false};
 const delay=ms=>new Promise(r=>setTimeout(r,ms));
 async function syncWorld(q,token){
  if(!loaded){frame.src='/godot/index.html?embedded=1';loaded=true}
  let sent=false;
  for(let i=0;i<240;i++){
   if(token!==epoch)return false;
   try{
    const w=frame.contentWindow, snapshot=JSON.parse(w.possiblyGodotState||'null');
    if(!sent&&snapshot&&w.possiblyGodotCommand&&!w.possiblyGodotBusy){sent=command('mission',q.domain,JSON.stringify(q.clues.map(({label,...observation})=>observation)),q.candidate??0,String(token));continue}
    if(sent&&snapshot?.game_request_id===String(token)&&snapshot.state_id===q.state_id&&snapshot.candidate===(q.candidate??0)&&snapshot.game_mode&&!w.possiblyGodotBusy)return true;
    const failure=JSON.parse(w.possiblyGodotError||'null');if(failure?.game_request_id===String(token)){return Promise.reject(Error(failure.error))}
   }catch{}
   await delay(250)
  }
  throw Error('World did not finish loading. Scientific result is available in the notebook.');
 }
 function render(q){
  $('gameStage').hidden=false;$('missionTitle').textContent=q.title;$('missionBrief').textContent=q.brief;$('gameCount').textContent=q.count;
  $('gameMeter').style.width=(100*(1-(q.count-1)/Math.max(1,q.initial_count-1)))+'%';
  $('gameProgress').textContent=q.solved?'Discovery confirmed':'Expedition in progress';
  $('gameClues').replaceChildren();
  for(const c of q.clues){const li=document.createElement('li');li.textContent=c.label+': '+c.value;$('gameClues').append(li)}
  $('scanClue').textContent=q.solved?'Destination identified':q.clues.length===q.max_clues?'All readings collected':'Use '+q.tool.toLowerCase()+' · collect reading';
  $('gameEvidence').textContent=JSON.stringify({mission:q.mission,status:q.status,clues:q.clues,remaining:q.count,state_id:q.state_id,receipt_id:q.receipt_id,selected:q.selected,candidates:q.candidates},null,2);
  for(const b of cards.children)b.setAttribute('aria-pressed',String(b.dataset.mission===q.mission));
 }
 function controls(){$('gameRoute').disabled=busy||!state||experiment||state.domain!=='terrain';$('gameWave').disabled=busy||!state||experiment;$('gameWaveToggle').hidden=!experiment;$('gameWaveReturn').hidden=!experiment;for(const id of ['scanClue','gamePrev','gameNext','gameUndo','gameRestart','gameInspector'])$(id).disabled=busy||!state;$('scanClue').disabled=busy||!state||state.solved||state.clues.length===state.max_clues;$('gamePrev').disabled=busy||!state||state.candidate===0;$('gameNext').disabled=busy||!state||state.candidate>=state.count-1;$('gameUndo').disabled=busy||!state||!state.clues.length;for(const b of cards.children)b.disabled=busy;$('guideForm').querySelector('button').disabled=chatBusy||!state}
 async function advance(id,count=0,candidate=0){
  if(busy)return;experiment=false;$('gameExperiment').textContent='';busy=true;const token=++epoch;controls();$('gameFeedback').textContent='Surveying the possibility space…';
  try{const q=await api('game/mission',{mission:id,count,candidate});if(token!==epoch)return;missionId=id;state={...q,candidate:Math.min(candidate,Math.max(0,q.count-1))};inspector=false;render(state);$('gameFeedback').textContent='Loading the Godot world…';await syncWorld(state,token);if(token!==epoch)return;$('gameFeedback').textContent=state.solved?'Discovery complete. You found the only world that fits these readings.':state.clues.length?'Reading recorded. Compare the worlds that still fit.':'Your scanner is ready. Collect the first reading.'}
  catch(e){if(token===epoch)$('gameFeedback').textContent=e.message}finally{if(token===epoch){busy=false;controls()}}
 }
 async function load(){
  try{const q=await api('game/missions');guideReady=q.guide_model_configured;guideRunner=q.guide_runner_configured;$('guideProvider').querySelector('option[value="mesh"]').textContent=q.mesh_configured?"NeuralMesh specialists":"NeuralMesh · endpoint not configured";$('guideMode').textContent=guideReady?'AI guide · grounded in the scientific notebook':guideRunner?'AI guide · project runner; questions are visible to repository collaborators; responses may take minutes':'Field guide · repository knowledge; language model not connected';
  for(const m of q.missions){const b=document.createElement('button');b.className='mission-card';b.dataset.mission=m.id;b.setAttribute('aria-pressed','false');const title=document.createElement('strong');title.textContent=m.title;const detail=document.createElement('span');detail.textContent=m.brief;b.append(title,detail);b.onclick=()=>advance(m.id);cards.append(b)}
  const cat=$('gameCatalogues');const p=document.createElement('p');p.className='game-catalogue';p.textContent=q.catalogues.length?q.catalogues.length+' scientific data layers available in the atlas.':'Scientific catalogues are not provisioned on this host; the two synthetic expeditions work without external data.';cat.append(p);
  }catch(e){$('gameProgress').textContent='Engine unavailable';$('guideMode').textContent=e.message}
 }
 $('scanClue').onclick=()=>advance(missionId,state.clues.length+1);
 $('gamePrev').onclick=()=>advance(missionId,state.clues.length,state.candidate-1);
 $('gameNext').onclick=()=>advance(missionId,state.clues.length,state.candidate+1);
 $('gameUndo').onclick=()=>advance(missionId,state.clues.length-1);
 $('gameRestart').onclick=()=>advance(missionId);
 $('gameInspector').onclick=()=>{inspector=!inspector;command('game_mode',!inspector);$('gameInspector').textContent=inspector?'Return to expedition view':'Show original Godot controls'};
 $('gameExport').onclick=()=>{if(!state)return;const url=URL.createObjectURL(new Blob([JSON.stringify(state,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=state.mission+'-receipt.json';a.click();URL.revokeObjectURL(url)};
 $('gameRoute').onclick=async()=>{if(!state||busy||experiment)return;busy=true;controls();$('gameExperiment').textContent='Computing and independently checking route…';try{frame.contentWindow.possiblyGameRoute='';command('route');for(let i=0;i<100;i++){await delay(200);const raw=frame.contentWindow.possiblyGameRoute;if(raw){const q=JSON.parse(raw);$('gameExperiment').textContent='Gold route: optimal synthetic cost '+q.cost+' · '+q.points.length+' positions · verified by Dijkstra.';return}}throw Error('Route visualization did not return')}catch(e){$('gameExperiment').textContent=e.message}finally{busy=false;controls()}};
 $('gameWave').onclick=async()=>{if(!state||busy)return;busy=true;controls();$('gameExperiment').textContent='Computing a numerical wave…';try{frame.contentWindow.possiblyGameWave='';command('wave');for(let i=0;i<100;i++){await delay(200);const raw=frame.contentWindow.possiblyGameWave;if(raw){const q=JSON.parse(raw);experiment=true;$('gameExperiment').textContent='Wave chamber: '+q.steps+' time steps · analytic RMS error '+q.l2_error.toFixed(6)+' · scaled display, not ocean water.';return}}throw Error('Wave visualization did not return')}catch(e){$('gameExperiment').textContent=e.message}finally{busy=false;controls()}};
 $('gameWaveToggle').onclick=()=>command('wave_toggle');
 $('gameWaveReturn').onclick=()=>advance(missionId,state.clues.length,state.candidate);
 $('gameFullscreen').onclick=()=>frame.requestFullscreen?.();
 for(const b of document.querySelectorAll('[data-camera]'))b.onclick=()=>command('camera',b.dataset.camera);
 for(const b of document.querySelectorAll('[data-lab]'))b.onclick=()=>document.querySelector('[data-tab="'+b.dataset.lab+'"]').click();
 $('guideForm').onsubmit=async e=>{e.preventDefault();const question=$('guideQuestion').value.trim();if(!question||!state||chatBusy)return;chatBusy=true;controls();$('guideQuestion').value='';say(question,'player');$('guideMode').textContent='Guide is considering your question…';try{let q=await api('game/guide',{mission:missionId,count:state.clues.length,candidate:state.candidate,question,history:history.slice(-6),provider:$('guideProvider').value});if(['runner','mesh'].includes(q.mode)){const mode=q.mode,request=q.request_id,path=mode==='mesh'?'game/mesh/status/':'game/guide/status/',sources=q.sources;for(let i=0;i<180;i++){await delay(5000);q=await api(path+request);if(q.mode!==mode){q.sources=q.sources??sources;break}if(q.activity)$('guideMode').textContent='NeuralMesh · '+(q.activity.running??0)+' workers running / '+(q.activity.finished??0)+' finished'}if(q.mode===mode)throw Error('Runner response timed out. Check GitHub Actions.')}say(q.answer,'guide',q.sources);history.push({role:'user',content:question},{role:'assistant',content:q.answer.slice(0,1500)});$('guideMode').textContent=q.mode==='model'?'AI guide · '+q.model:'Field guide · retrieved research, not model inference'}catch(err){say(err.message);$('guideMode').textContent='Guide unavailable; exploration still works'}finally{chatBusy=false;controls()}};
 document.addEventListener('possibly-tab',e=>{if(e.detail!=='game'){epoch++;busy=false;if(loaded){frame.removeAttribute('src');loaded=false}controls()}else if(state){advance(missionId,state.clues.length,state.candidate)}});
 controls();load();
}
