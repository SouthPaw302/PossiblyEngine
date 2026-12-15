import {createRenderer} from './space-renderer.js';
export function initSpaces(api,route){
 const $=id=>document.getElementById(id),domain=$('spaceDomain'),frame=$('godotFrame');
 let renderer,packet=null,scene=null,busy=false,catalogues=[],loaded=false,handoffEpoch=0,lastCount=null;
 let logs={terrain:[],stellar:[]},reference=null,referencePacket=null,referenceRenderer=null,comparisonEpoch=0;
 const refKey="possibly-saved-inverse-v1";
 const journalKey="possibly-notebook-v1";let journal=[],advice=null,adviceEpoch=0;
 try{const saved=JSON.parse(localStorage.getItem(journalKey)||"[]");if(Array.isArray(saved))journal=saved.slice(0,50)}catch{}
 try{const saved=JSON.parse(sessionStorage.getItem(refKey)||"null");if(saved&&typeof saved.model==="string"&&Array.isArray(saved.observations)&&saved.observations.length<=12)reference=saved}catch{}
 const refOf=q=>({observations:q.observation_log,candidate:q.selected_index,state_id:q.state_id,candidate_id:q.selected_id});
 const status=s=>$('spaceStatus').textContent=s;
 function restore(){try{const x=JSON.parse(sessionStorage.getItem('possibly-observations-v1')||'{}');for(const k of Object.keys(logs))if(Array.isArray(x[k])&&x[k].length<=12)logs[k]=x[k]}catch{}}
 restore();
 const isAtlas=()=>domain.value.startsWith('catalogue-');
 const isInverse=()=>domain.value.startsWith('inverse-');
 const opt=(v,t)=>{const o=document.createElement('option');o.value=String(v);o.textContent=t;return o};
 let drawQueued=false;const draw=()=>{if(drawQueued)return;drawQueued=true;requestAnimationFrame(()=>{drawQueued=false;const args=['spaceOrbit','spacePitch','spaceZoom'].map(id=>Number($(id).value));renderer?.draw(...args);if(!$('spaceReferenceView').hidden)referenceRenderer?.draw(...args)})};
 try{renderer=createRenderer($('spaceCanvas'));new ResizeObserver(draw).observe($('spaceCanvas'))}catch(e){$('spaceCaption').textContent=e.message}
 for(const id of ['spaceOrbit','spacePitch','spaceZoom'])$(id).oninput=draw;
 let drag=null;const canvas=$('spaceCanvas');
 canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)};
 canvas.onpointermove=e=>{if(!drag)return;$('spaceOrbit').value=(Number($('spaceOrbit').value)+(e.clientX-drag[0])*.45+360)%360;$('spacePitch').value=Math.max(-70,Math.min(80,Number($('spacePitch').value)+(e.clientY-drag[1])*.4));drag=[e.clientX,e.clientY];draw()};
 canvas.onpointerup=canvas.onpointercancel=()=>{drag=null};
 const resetCamera=()=>{$('spaceOrbit').value=42;$('spacePitch').value=34;$('spaceZoom').value=100;draw()};
 $('spaceCameraReset').onclick=resetCamera;
 $('spaceQuality').onchange=()=>{renderer?.setQuality($('spaceQuality').value);referenceRenderer?.setQuality($('spaceQuality').value)};
 canvas.addEventListener('keydown',e=>{const keys={ArrowLeft:['spaceOrbit',-12],ArrowRight:['spaceOrbit',12],ArrowUp:['spacePitch',8],ArrowDown:['spacePitch',-8],'+':['spaceZoom',10],'=':['spaceZoom',10],'-':['spaceZoom',-10]};if(e.key==='Home'){e.preventDefault();resetCamera();return}const a=keys[e.key];if(a){e.preventDefault();const el=$(a[0]);el.value=a[0]==='spaceOrbit'?(Number(el.value)+a[1]+360)%360:Math.min(Number(el.max),Math.max(Number(el.min),Number(el.value)+a[1]));draw()}});
 canvas.addEventListener('wheel',e=>{e.preventDefault();$('spaceZoom').value=Math.max(40,Math.min(250,Number($('spaceZoom').value)-e.deltaY*.12));draw()},{passive:false});
 function controls(){const cat=isAtlas();$('spaceConstraint').hidden=cat;$('spaceRecordWrap').hidden=!cat;for(const id of ['spaceDomain','spaceField','spaceValue','spaceKind','spaceSigma','spaceObserve','spaceUndo','spaceReset','spaceOpenRecord','spaceRecord','spaceCandidates'])$(id).disabled=busy;
 $('spaceObserve').disabled=busy||cat||!packet||logs[domain.value]?.length>=12;$('spaceUndo').disabled=busy||cat||!logs[domain.value]?.length;
 $('spaceGodot').disabled=busy||!packet;$('spaceExport').disabled=busy||!packet;
 const count=cat?packet?.rows??0:packet?.solver?.admitted_count??0;const i=packet?.selected_index??0;
 $('spacePrev').disabled=busy||!packet||i<=0;$('spaceNext').disabled=busy||!packet||i+1>=count;
 $('spaceExample').disabled=busy||cat||!packet?.selected||logs[domain.value]?.length>=12;
 for(const b of $('spaceDestinations').querySelectorAll('button')){b.disabled=busy;b.setAttribute('aria-pressed',String(b.dataset.space===domain.value))}
 $('spaceCanvas').setAttribute('aria-busy',String(busy));
 $('spaceCompareTools').hidden=!isInverse();$('spaceJournal').hidden=!isInverse();$('spaceCompanion').hidden=!isInverse();
 $('spaceJournalSave').disabled=busy||!packet?.selected_id||!packet?.solver?.complete;$('spaceAsk').disabled=busy||!packet?.selected_id||!packet?.solver?.complete;
 $('spacePin').disabled=busy||!isInverse()||!packet?.selected_id||!packet?.solver?.complete;
 $('spaceRevisit').disabled=busy||!reference||reference.model!==domain.value.slice(8);
 $('spaceClearReference').disabled=busy||!reference;
 }
 function hideComparison(){
  $('spaceReferenceView').hidden=true;$('spaceCurrentTag').hidden=true;$('spaceViews').classList.remove('comparing');$('spaceCompareDetails').hidden=true;
  renderer?.setComparisonRadius(null);referenceRenderer?.setComparisonRadius(null);draw();
 }
 async function updateComparison(q,key){
   const epoch=++comparisonEpoch;
   if(!reference||!key.startsWith('inverse-')||reference.model!==key.slice(8)){hideComparison();$('spaceCompareStatus').textContent=reference?'A reference is saved in another experiment. Return to it to compare.':'Save an alternative to compare it with another.';return}
   if(!q.selected_id||!q.solver.complete){hideComparison();$('spaceCompareStatus').textContent='No complete current alternative to compare. The saved reference is retained.';return}
   $('spaceCompareStatus').textContent='Checking saved reference against the current evidence…';
   try{
     if(!referencePacket||referencePacket.selected_id!==reference.candidate_id||referencePacket.state_id!==reference.state_id){
       const a=await api('possibility/reconstruct',{model:reference.model,observations:reference.observations,candidate:reference.candidate});
       if(a.state_id!==reference.state_id||a.selected_id!==reference.candidate_id)throw Error('Saved reference failed identity verification.');
       referencePacket=a;
     }
     const {model,...ref}=reference;
     const c=await api('possibility/compare',{model,reference:ref,current:refOf(q)});
     if(epoch!==comparisonEpoch)return;
     if(c.reference.candidate_id!==reference.candidate_id||c.current.candidate_id!==q.selected_id||c.current.state_id!==q.state_id)throw Error('Comparison identity mismatch.');
     if(!referenceRenderer){referenceRenderer=createRenderer($('spaceReferenceCanvas'));new ResizeObserver(draw).observe($('spaceReferenceCanvas'))}
     referenceRenderer.setScene(referencePacket,false);
     const radius=Math.max(renderer?.getRadius()||1,referenceRenderer.getRadius());
     renderer?.setComparisonRadius(radius);referenceRenderer.setComparisonRadius(radius);
     referenceRenderer.setQuality($('spaceQuality').value);
     $('spaceViews').classList.add('comparing');$('spaceReferenceView').hidden=false;$('spaceCurrentTag').hidden=false;
     $('spaceCompareStatus').textContent=(c.same_evidence?'Same readings. ':'Different reading histories. ')+(c.reference_still_admitted?'Saved alternative still fits current readings.':'Saved alternative no longer fits current readings.')+(c.same_candidate?' Same candidate.':' '+c.changes.length+' properties differ.');
     $('spaceCompareRows').replaceChildren(...c.changes.map(row=>{const tr=document.createElement('tr');for(const val of [row.field.replaceAll('_',' '),row.reference+' '+row.unit,row.current+' '+row.unit]){const td=document.createElement('td');td.textContent=val;tr.append(td)}return tr}));
     $('spaceCompareDetails').hidden=!c.changes.length;
     window.possiblyComparison={id:c.comparison_id,same_evidence:c.same_evidence,same_candidate:c.same_candidate,reference_still_admitted:c.reference_still_admitted,changes:c.changes,reference:c.reference,current:c.current};
     draw();
   }catch(e){if(epoch===comparisonEpoch){hideComparison();$('spaceCompareStatus').textContent='Reference comparison unavailable: '+e.message}}
 }
 $('spacePin').onclick=async()=>{if(busy||!packet?.selected_id||!isInverse())return;reference={model:domain.value.slice(8),...refOf(packet)};referencePacket=packet;try{sessionStorage.setItem(refKey,JSON.stringify(reference))}catch{}busy=true;controls();try{await updateComparison(packet,domain.value)}finally{busy=false;controls()}};
 $('spaceClearReference').onclick=()=>{if(busy)return;reference=null;referencePacket=null;comparisonEpoch++;try{sessionStorage.removeItem(refKey)}catch{}window.possiblyComparison=null;hideComparison();$('spaceCompareStatus').textContent='Reference cleared.';controls()};
 $('spaceRevisit').onclick=()=>{if(!busy&&reference?.model===domain.value.slice(8)){refresh(reference.candidate,reference.observations,reference)}};
 function storeJournal(){try{localStorage.setItem(journalKey,JSON.stringify(journal));return true}catch{return false}}
 function journalList(){
   $('spaceJournalList').replaceChildren(...journal.map((entry,i)=>{
     const row=document.createElement('div');row.className='journal-row';
     const title=document.createElement('span');title.textContent=String(entry.title||'Saved exploration')+' · '+String(entry.count??'?')+' alternatives';
     const open=document.createElement('button');open.textContent='Revisit';open.onclick=async()=>{
       if(busy)return;try{
        const verified=await api('possibility/notebook/verify',{entry});domain.value='inverse-'+verified.model;
        if(!domain.value)throw Error('Model unavailable');
        await refresh(verified.reference.candidate,verified.reference.observations,verified.reference);
        $('spaceJournalStatus').textContent='Saved exploration replay requested.';
       }catch(e){$('spaceJournalStatus').textContent='Cannot verify saved exploration: '+e.message}
     };
     const remove=document.createElement('button');remove.textContent='Remove';remove.onclick=()=>{journal.splice(i,1);storeJournal();journalList()};
     row.append(title,open,remove);return row;
   }));
 }
 $('spaceJournalSave').onclick=async()=>{if(busy||!packet?.selected_id||!isInverse())return;const q=packet,key=domain.value;busy=true;controls();try{
    const entry=await api('possibility/notebook',{model:key.slice(8),reference:refOf(q),note:$('spaceJournalNote').value});
    if(entry.reference.state_id!==q.state_id)throw Error('State mismatch');
    journal=[entry,...journal.filter(e=>e.entry_id!==entry.entry_id)].slice(0,50);const persisted=storeJournal();journalList();$('spaceJournalStatus').textContent=persisted?'Saved in this browser. Export for a portable backup.':'Saved for this session only. Export to keep it.';
 }catch(e){$('spaceJournalStatus').textContent=e.message}finally{busy=false;controls()}};
 $('spaceJournalExport').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify({schema:'possibly.notebook-export.v1',entries:journal},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='possibly-notebook.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 $('spaceJournalImport').onchange=async()=>{if(busy)return;const file=$('spaceJournalImport').files[0];if(!file)return;busy=true;controls();try{
    if(file.size>2_000_000)throw Error('Notebook exceeds 2 MB');
    const data=JSON.parse(await file.text());if(data.schema!=='possibly.notebook-export.v1'||!Array.isArray(data.entries)||data.entries.length>50)throw Error('Invalid notebook format');
    const accepted=[];for(const entry of data.entries)accepted.push(await api('possibility/notebook/verify',{entry}));
    journal=[...new Map([...accepted,...journal].map(e=>[e.entry_id,e])).values()].slice(0,50);storeJournal();journalList();$('spaceJournalStatus').textContent=accepted.length+' entries independently verified and imported.';
 }catch(e){$('spaceJournalStatus').textContent='Import rejected: '+e.message}finally{busy=false;controls();$('spaceJournalImport').value=''}};
 $('spaceAsk').onclick=async()=>{if(busy||!packet?.selected_id||!isInverse())return;const q=packet,epoch=++adviceEpoch;
   const input={model:domain.value.slice(8),reference:refOf(q),question:$('spaceQuestion').value.trim()||'What should I measure next?',provider:$('spaceProvider').value};
   advice=null;$('spaceApplySuggestion').hidden=true;$('spaceAnswer').textContent='Checking the current evidence…';
   try{
     let r=await api('possibility/advice',input);
     if(epoch!==adviceEpoch||packet?.state_id!==q.state_id||packet?.selected_id!==q.selected_id)return;
     $('spaceAnswer').textContent=r.answer+' '+(r.provider_status||'');advice=r.recommendation;
     $('spaceApplySuggestion').hidden=advice?.action!=='measure';
     if(r.mode==='mesh-pending'){
       for(let i=0;i<90;i++){await new Promise(resolve=>setTimeout(resolve,2000));if(epoch!==adviceEpoch)return;
         const m=await api('possibility/advice/mesh/'+encodeURIComponent(r.request_id),input);
         if(epoch!==adviceEpoch)return;
         if(m.mode==='mesh-verified-proposal'){$('spaceAnswer').textContent=r.answer+' NeuralMesh proposal verified. '+(m.distributed_verified?'Multiworker execution reported.':'Distributed execution not established.');break}
       }
     }
   }catch(e){if(epoch===adviceEpoch)$('spaceAnswer').textContent='Guide unavailable: '+e.message}
 };
 $('spaceApplySuggestion').onclick=()=>{if(advice?.action==='measure'&&packet?.fields.some(f=>f.name===advice.field)){$('spaceField').value=advice.field;$('spaceValue').focus();$('spaceAnswer').textContent='Suggested reading selected. Enter your own value; nothing has been applied.'}};
 journalList();
 async function refresh(candidate=0,observations=null,expected=null){
  if(busy)return;adviceEpoch++;advice=null;$('spaceApplySuggestion').hidden=true;$('spaceAnswer').textContent='';busy=true;controls();const key=domain.value,cat=isAtlas();status('Computing verified state…');
  try{
   const q=cat?await api('game/atlas',{key:key.slice(10),candidate}):isInverse()?await api('possibility/reconstruct',{model:key.slice(8),observations:observations??logs[key]??[],candidate}):await api('navigate',{domain:key,observations:observations??logs[key],candidate,limit:null,render_extent:32});
   if(expected&&(q.state_id!==expected.state_id||q.selected_id!==expected.candidate_id))throw Error("Saved reference no longer matches the solver.");
   const previous=scene?.key===key?lastCount:null;
   packet=q;scene={atlas:cat,key,candidate:cat?q.selected_index:q.selected_index??0};
   lastCount=cat?q.rows:q.solver.admitted_count;
   $('spaceCount').textContent=String(lastCount);
   $('spaceCountLabel').textContent=cat?'source records':lastCount===1?'possible answer':'possible answers';
   $('spaceMode').textContent=cat?(q.origin||'Catalogue').toUpperCase()+' · SOURCE RECORD':'SYNTHETIC EXPERIMENT';
   $('spaceTitle').textContent=q.title;
   if(cat){
      $('spaceAlternativesTitle').textContent='Catalogue observation';$('spacePlan').textContent='Catalogue browsing is not inverse reconstruction.';
      $('spaceCandidates').replaceChildren(opt(q.selected_index,q.selected?.label||'Record'));
      $('spaceRecord').value=q.selected_index;$('spaceRecord').max=q.rows-1;
      $('spaceSelection').textContent=q.origin+' · '+q.rows+' stored records; these are not candidate realities.';
      $('spaceEvidence').textContent=JSON.stringify({source:q.source,selected:q.selected,exploration:q.exploration,stellar:q.stellar_reconstruction},null,2);
      status(q.displayed+' visualized · '+q.rows+' source records');
      $('spaceCaption').textContent=q.interpretation+' Web surface shading is illustrative; source imagery is available in Godot when provisioned.';
   }else{
      logs[key]=q.observation_log;
      try{sessionStorage.setItem('possibly-observations-v1',JSON.stringify(logs))}catch{}
      const selectedField=$('spaceField').value;
      $('spaceField').replaceChildren(...q.fields.map(x=>opt(x.name,x.label+' ('+x.unit+')')));
      if(q.fields.some(x=>x.name===selectedField))$('spaceField').value=selectedField;
      $('spaceAlternativesTitle').textContent='Admissible alternatives';
      $('spaceCandidates').replaceChildren(...q.solver.candidates.map((x,i)=>opt(i,key.startsWith('inverse-')?'Alternative '+(i+1):key==='terrain'?'Terrain seed '+x.seed:'Star '+(Number(x.index)+1))));
      if(q.selected_index!==null)$('spaceCandidates').value=q.selected_index;
      $('spaceSelection').textContent=q.selected?'Candidate '+(q.selected_index+1)+' of '+q.solver.admitted_count+' · '+Object.entries(q.selected).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join(' · '):'No candidate matches all readings. Undo a reading or reset to try again.';
      $('spaceReadingCount').textContent=String(logs[key].length);
      $('spaceReadingList').replaceChildren(...logs[key].map(o=>{const li=document.createElement('li');li.textContent=o.variable.replaceAll('_',' ')+' = '+o.value+(o.kind==='stddev'?' ± '+o.sigma:'');return li}));
      $('spaceEvidence').textContent=JSON.stringify({state_id:q.state_id,receipt_id:q.receipt_id,evidence:q.evidence,proof:q.solver.proof,complete:q.solver.complete,measurement_plan:q.measurement_plan,limitations:q.limitations},null,2);
      const count=q.solver.admitted_count;
      status(!q.solver.complete?'Search incomplete. More possibilities may exist.':count===0?'No answer fits these readings.':count===1?'One answer fits this model.':previous!==null&&previous>count?(previous-count)+' alternatives removed; '+count+' remain.':count+' answers fit the available readings.');
      $('spaceCaption').textContent=q.limitations?'Bounded model · not a real-world reconstruction. Full limitations are in the scientific notebook.':'Synthetic experiment · selected objects and measurement probes are highlighted.';
      const recommended=(q.measurement_plan||[]).find(x=>x.expected_information_bits>0);
      $('spacePlan').textContent=(q.measurement_plan||[]).filter(x=>x.expected_information_bits>0).map(x=>x.field.replaceAll('_',' ')+': '+x.expected_information_bits.toFixed(3)+' bits ('+x.possible_outcomes+' outcomes)').join('\n')||'No discriminating perfect measurement in the current model.';
      $('spaceNextHint').textContent=recommended?'Try measuring '+recommended.field.replaceAll('_',' ')+'. It can distinguish '+recommended.possible_outcomes+' possible outcomes.':count===0?'Undo a reading to recover possible answers.':count===1?'This model has one matching answer. You can compare or reset.':'Choose a reading to test the current alternatives.';
   }
   const counts=renderer?.setScene(q,cat)||null;draw();
   window.possiblyBrowserSpace={domain:key,atlas:cat,candidate_id:q.selected_id??null,state_id:q.state_id??null,receipt_id:q.receipt_id??null,record_id:q.selected?.id??null,layer_sha256:q.exploration?.evidence?.layer_sha256??null,candidate:q.selected_index,counts,admitted:q.solver?.admitted_count??null};
   await updateComparison(q,key);
  }catch(e){status('Request failed: '+e.message);if(scene?.key!==key){packet=null;scene=null;renderer?.setScene({geometry:{}},false);draw()}}
  finally{busy=false;controls()}
 }
 async function load(){
   if(loaded)return;loaded=true;
   try{const m=await api('possibility/models');const g=document.createElement('optgroup');g.label='Inverse reconstruction experiments';for(const model of m.models){const k='inverse-'+model.id;logs[k]=[];g.append(opt(k,model.title))}domain.append(g);
   const titles={stellar:'Stars',planet:'Planets',earth:'Terrain',life:'Deep time',molecule:'Molecules',artifact:'Objects',math:'Mathematics'};
   for(const model of m.models){const b=document.createElement('button');b.dataset.space='inverse-'+model.id;b.setAttribute('aria-pressed','false');b.textContent=titles[model.id]||model.title;b.title=model.description;b.onclick=()=>{if(busy)return;domain.value=b.dataset.space;domain.onchange()};$('spaceDestinations').append(b)}
   restore();const q=await api('health');catalogues=q.catalogues||[];const group=document.createElement('optgroup');group.label='Scientific observations available on this host';for(const d of catalogues)group.append(opt('catalogue-'+d.key,d.title+' · '+d.rows));if(catalogues.length)domain.append(group)}
   catch(e){status(e.message)}
   await refresh();
 }
 domain.onchange=()=>{packet=null;scene=null;hideComparison();$('spaceRecord').value=0;refresh()};
 $('spaceKind').onchange=()=>$('spaceSigmaWrap').hidden=$('spaceKind').value!=='stddev';
 $('spaceObserve').onclick=()=>{const value=$('spaceValue').value.trim(),kind=$('spaceKind').value;if(!value){status('Enter a reported or hypothetical value.');return}const sigma=kind==='stddev'?$('spaceSigma').value.trim():null;if(kind==='stddev'&&!sigma){status('Enter a positive standard deviation.');return}refresh(0,[...logs[domain.value],{variable:$('spaceField').value,value,kind,sigma}])};
 $('spaceExample').onclick=()=>{if(busy||!packet?.selected||isAtlas())return;const plan=packet.measurement_plan?.find(x=>x.expected_information_bits>0);const field=plan?.field||packet.fields.find(x=>packet.selected[x.name]!=null&&!logs[domain.value].some(o=>o.variable===x.name))?.name||$('spaceField').value;const val=packet.selected[field];if(val==null){status('Choose a measurement available for this candidate.');return}$('spaceField').value=field;$('spaceValue').value=String(val);$('spaceKind').value='exact';$('spaceKind').onchange();$('spaceObserve').click()};
 $('spacePrev').onclick=()=>refresh((packet?.selected_index??0)-1);
 $('spaceNext').onclick=()=>refresh((packet?.selected_index??0)+1);
 $('spaceUndo').onclick=()=>refresh(0,logs[domain.value].slice(0,-1));
 $('spaceReset').onclick=()=>refresh(0,[]);
 $('spaceCandidates').onchange=()=>{if(!isAtlas())refresh(Number($('spaceCandidates').value))};
 $('spaceValue').addEventListener('keydown',e=>{if(e.key==='Enter'&&!$('spaceObserve').disabled){e.preventDefault();$('spaceObserve').click()}});
 $('spaceOpenRecord').onclick=()=>{const i=Number($('spaceRecord').value);if(Number.isInteger(i)&&i>=0&&i<=Number($('spaceRecord').max))refresh(i);else status('Choose a valid source record.')};
 $('spaceExport').onclick=()=>{if(!packet)return;const url=URL.createObjectURL(new Blob([JSON.stringify(packet,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='possibly-space.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 $('spaceGodot').onclick=async()=>{
   if(!packet||busy)return;
   const q=packet,s={...scene},token=String(++handoffEpoch),observationLog=s.atlas?null:JSON.stringify(logs[s.key]);
   route('godot');$('spaceHandoff').textContent='Loading the same scientific state in Godot…';
   let sent=false;
   for(let i=0;i<360;i++){
      if(token!==String(handoffEpoch)||$('godot').hidden)return;
      try{
        const w=frame.contentWindow;
        if(!sent&&w.possiblyGodotCommand&&w.possiblyGodotState&&!w.possiblyGodotBusy){
          if(s.atlas){w.possiblyLabResult='';w.possiblyGodotCommand('atlas_lab',s.key.slice(10),s.candidate)}
          else if(s.key.startsWith('inverse-'))w.possiblyGodotCommand('inverse_view',s.key.slice(8),observationLog,s.candidate,token);
          else w.possiblyGodotCommand('space_view',s.key,observationLog,s.candidate,0,token);
          sent=true;
        }else if(sent&&!w.possiblyGodotBusy){
          if(s.atlas&&w.possiblyLabResult){const g=JSON.parse(w.possiblyLabResult);if(g.error)throw Error(g.error);if(g.selected?.id===q.selected?.id&&g.exploration?.evidence?.layer_sha256===q.exploration?.evidence?.layer_sha256&&g.selected_index===q.selected_index){$('spaceHandoff').textContent='Verified same source row and layer revision.';return}}
          if(!s.atlas){const g=JSON.parse((s.key.startsWith('inverse-')?w.possiblyInverseState:w.possiblyGodotState)||'null');if(g?.game_request_id===token){if(g.state_id!==q.state_id||g.candidate!==q.selected_index||g.admitted!==q.solver.admitted_count||(s.key.startsWith("inverse-")&&g.candidate_id!==q.selected_id))throw Error('Godot state identity differs from browser state.');$('spaceHandoff').textContent='Verified same possibility state, candidate and admitted count.';return}}
        }
      }catch(e){if(sent){$('spaceHandoff').textContent='Handoff not verified: '+e.message;return}}
      await new Promise(r=>setTimeout(r,250));
   }
   $('spaceHandoff').textContent='Godot did not verify the selected state; browser evidence remains intact.';
 };
 document.addEventListener('possibly-tab',e=>{if(e.detail==='spaces'){if(!loaded)load();else {restore();refresh(scene?.candidate??0);draw()}}});
 controls();
}
