const $=id=>document.getElementById(id);
let state={},patients=[],followups=[],selected=null,selectedId='',sending=false,refreshing=false;
const selectedReminders={};
const timing=m=>`${m.timing==='before_meal'?'Before':'After'} ${m.meal} · ${m.dose_display} · ${m.reminder_time}`;
const statusLabel=s=>s==='taken'?'Taken':s==='not_taken'?'Not taken':'Not confirmed';
function renderMedicines(target,result){target.replaceChildren();if(!result?.medicines?.length){target.append(element('p','tiny','Medicine results will appear after the call.'));return;}for(const m of result.medicines){const row=element('div','medicine-result');row.append(element('strong','',m.medicine_name),element('span','badge '+m.status,statusLabel(m.status)));row.append(element('div','tiny',`${m.dose_display} · ${m.meal_timing==='before_meals'?'Before':'After'} ${m.meal}`));row.append(element('div','tiny',m.answer_description));target.append(row);}}
function message(text,error=false){$('message').textContent=text;$('message').className='message'+(error?' error':'');$('message').hidden=false;}
async function api(path,data){const r=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json','X-Local-App':'vobiz-test'},body:JSON.stringify(data)}:{});const result=await r.json();if(!r.ok)throw Error(result.error||'Request failed');return result;}
const terminal=new Set(['completed','rejected','no-answer','busy','failed','canceled','cancelled','stopped','error','balance-low']);
function canCall(){return state.verified&&!sending&&!state.busy&&!state.cooldown&&!followups.some(r=>!terminal.has(r.status));}
function element(tag,cls,text){const el=document.createElement(tag);el.className=cls||'';if(text!==undefined)el.textContent=text;return el;}
function render(){

 $('agentName').textContent=state.agent?.name||'Kavya';$('connection').textContent=state.verified?'Connected to Bolna ✓':state.configured?'Verifying account…':'Add your Bolna account to begin';$('provider').textContent=state.agent?.provider||'—';$('caller').textContent='Calls use the phone number in the selected patient record.';
 $('summaryStatus').textContent=state.agent?.summaryEnabled?'Call summaries enabled':'Call summaries are off. Enable them for future calls.';$('enableSummary').hidden=!state.verified||state.agent?.summaryEnabled;
 const list=$('patients');list.replaceChildren();
 for(const p of patients){
   const card=element('article','patient');const row=element('div','row');row.append(element('h3','',p.name_tamil),element('span','badge',p.id));card.append(row,element('div','tiny',(p.name!==p.name_tamil?p.name+' · ':'')+p.phone));
   for(const m of p.medicines)card.append(element('p','tiny',`${m.name_tamil!==m.name?m.name_tamil+' ('+m.name+')':m.name} — ${timing(m)}`));
   const prior=followups.find(r=>r.patient_id===p.id);const latestText=prior?(prior.error||(prior.result?.processing_status==='processing'?'Results processing…':prior.summary||'Call results pending.')):'';
   const overview=element('div','result',prior?`${prior.status}: ${latestText}`:'No follow-up call yet.');
   if(prior?.result){const meds=element('div','');renderMedicines(meds,prior.result);overview.append(meds);overview.append(element('p','tiny','Other issues: '+prior.result.issues_description));}card.append(overview);
   const optedOut=followups.some(f=>f.patient_id===p.id&&f.result?.opt_out_requested==='yes');
   const buttons=element('div','actions');const call=element('button','primary',optedOut?'Opted out':sending?'Requesting…':`Call ${p.name.split(' ')[0]}`);call.disabled=!canCall()||optedOut;call.onclick=()=>startCall(p.id,'all');buttons.append(call);
   const medicine=element('select','medicine-select');medicine.setAttribute('aria-label','Choose a reminder for '+p.name);const defaultOpt=element('option','','Choose a single reminder');defaultOpt.value='';medicine.append(defaultOpt);for(const m of p.medicines){const option=element('option','',`${m.name} · ${timing(m)}`);option.value=m.id;medicine.append(option);}medicine.value=selectedReminders[p.id]||'';medicine.onchange=()=>{selectedReminders[p.id]=medicine.value;};buttons.append(medicine);const reminder=element('button','secondary','Call selected reminder');reminder.disabled=!canCall()||optedOut;reminder.onclick=()=>medicine.value?startCall(p.id,medicine.value):message('Choose a medicine reminder first.',true);buttons.append(reminder);card.append(buttons);list.append(card);
 }
 $('activity').textContent=sending?'Requesting call…':state.cooldown?'Wait before another call.':'Choose a patient for a manual call.';
}
async function refresh(){if(refreshing)return;refreshing=true;try{state=await api('/api/bolna/status');if(state.configured&&!state.verified){await api('/api/bolna/verify',{});state=await api('/api/bolna/status');}patients=(await api('/api/patients')).patients;followups=(await api('/api/followups')).followups;render();}catch(err){message(err.message,true);}finally{refreshing=false;}}
async function startCall(patientId,medicineId){if(!canCall())return;sending=true;render();const patient=patients.find(p=>p.id===patientId);try{const result=await api('/api/followups/call',{patient_id:patientId,medicine_id:medicineId});selectedId=result.followup.id;message(`Call requested for ${patient.name_tamil}. Answer the phone listed for ${patient.name}. No other users will be called automatically.`);}catch(err){message(err.message,true);}finally{sending=false;await refresh();}}
$('toggle').onclick=()=>{$('settings').hidden=!$('settings').hidden;};
$('settings').onsubmit=async e=>{e.preventDefault();try{await api('/api/bolna/settings',{key:$('key').value.trim(),agentId:$('agentId').value.trim(),from:$('from').value.trim()});$('key').value='';$('settings').hidden=true;message('Kavya connected.');await refresh();}catch(err){message(err.message,true);}};
$('enableSummary').onclick=async()=>{try{await api('/api/bolna/summary',{});await refresh();}catch(err){message(err.message,true);}};
$('refresh').onclick=refresh;
refresh();setInterval(refresh,12000);
