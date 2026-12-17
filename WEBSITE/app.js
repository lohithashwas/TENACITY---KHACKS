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
 const list=$('patients');list.replaceChildren();
 for(const p of patients){
   const card=element('article','patient');const row=element('div','row');row.append(element('h3','',p.name_tamil),element('span','badge',p.id));card.append(row,element('div','tiny',(p.name!==p.name_tamil?p.name+' · ':'')+p.phone));
   for(const m of p.medicines)card.append(element('p','tiny',`${m.name_tamil!==m.name?m.name_tamil+' ('+m.name+')':m.name} — ${timing(m)}`));
   list.append(card);
 }
 $('activity').textContent='Patient records loaded.';
}
async function refresh(){if(refreshing)return;refreshing=true;try{patients=(await api('/api/patients')).patients;render();}catch(err){message(err.message,true);}finally{refreshing=false;}}
$('refresh').onclick=refresh;
refresh();setInterval(refresh,12000);
