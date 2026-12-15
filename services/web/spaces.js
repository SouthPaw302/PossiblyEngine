import {createRenderer} from './space-renderer.js';
export function initSpaces(api,route){
 const $=id=>document.getElementById(id),domain=$('spaceDomain'),frame=$('godotFrame');
 let renderer,packet=null,scene=null,busy=false,catalogues=[],loaded=false,handoffEpoch=0,lastCount=null;
 let logs={terrain:[],stellar:[]};
 const status=s=>$('spaceStatus').textContent=s;
 function restore(){try{const x=JSON.parse(sessionStorage.getItem('possibly-observations-v1')||'{}');for(const k of Object.keys(logs))if(Array.isArray(x[k])&&x[k].length<=12)logs[k]=x[k]}catch{}}
 restore();
 const isAtlas=()=>domain.value.startsWith('catalogue-');
 const isInverse=()=>domain.value.startsWith('inverse-');
 const opt=(v,t)=>{const o=document.createElement('option');o.value=String(v);o.textContent=t;return o};
 const draw=()=>renderer?.draw(Number($('spaceOrbit').value),Number($('spacePitch').value),Number($('spaceZoom').value));
 try{renderer=createRenderer($('spaceCanvas'));new ResizeObserver(draw).observe($('spaceCanvas'))}catch(e){$('spaceCaption').textContent=e.message}
 for(const id of ['spaceOrbit','spacePitch','spaceZoom'])$(id).oninput=draw;
 let drag=null;const canvas=$('spaceCanvas');
 canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)};
 canvas.onpointermove=e=>{if(!drag)return;$('spaceOrbit').value=(Number($('spaceOrbit').value)+(e.clientX-drag[0])*.45+360)%360;$('spacePitch').value=Math.max(-70,Math.min(80,Number($('spacePitch').value)+(e.clientY-drag[1])*.4));drag=[e.clientX,e.clientY];draw()};
 canvas.onpointerup=canvas.onpointercancel=()=>{drag=null};
 const resetCamera=()=>{$('spaceOrbit').value=42;$('spacePitch').value=34;$('spaceZoom').value=100;draw()};
 $('spaceCameraReset').onclick=resetCamera;
 $('spaceQuality').onchange=()=>renderer?.setQuality($('spaceQuality').value);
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
 }
 async function refresh(candidate=0,observations=null){
  if(busy)return;busy=true;controls();const key=domain.value,cat=isAtlas();status('Computing verified state…');
  try{
   const q=cat?await api('game/atlas',{key:key.slice(10),candidate}):isInverse()?await api('possibility/reconstruct',{model:key.slice(8),observations:observations??logs[key]??[],candidate}):await api('navigate',{domain:key,observations:observations??logs[key],candidate,limit:null,render_extent:32});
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
   window.possiblyBrowserSpace={domain:key,atlas:cat,state_id:q.state_id??null,receipt_id:q.receipt_id??null,record_id:q.selected?.id??null,layer_sha256:q.exploration?.evidence?.layer_sha256??null,candidate:q.selected_index,counts,admitted:q.solver?.admitted_count??null};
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
 domain.onchange=()=>{packet=null;scene=null;$('spaceRecord').value=0;refresh()};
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
          if(!s.atlas){const g=JSON.parse((s.key.startsWith('inverse-')?w.possiblyInverseState:w.possiblyGodotState)||'null');if(g?.game_request_id===token){if(g.state_id!==q.state_id||g.candidate!==q.selected_index||g.admitted!==q.solver.admitted_count)throw Error('Godot state identity differs from browser state.');$('spaceHandoff').textContent='Verified same possibility state, candidate and admitted count.';return}}
        }
      }catch(e){if(sent){$('spaceHandoff').textContent='Handoff not verified: '+e.message;return}}
      await new Promise(r=>setTimeout(r,250));
   }
   $('spaceHandoff').textContent='Godot did not verify the selected state; browser evidence remains intact.';
 };
 document.addEventListener('possibly-tab',e=>{if(e.detail==='spaces'){if(!loaded)load();else {restore();refresh(scene?.candidate??0);draw()}}});
 controls();
}
