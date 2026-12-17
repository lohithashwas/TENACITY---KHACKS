import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,readFile,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {contextFor,createFollowupStore} from './followups.mjs';
import {normalizePatientData} from './medicine-results.mjs';
const example=JSON.parse(await readFile(new URL('./data/patients.example.json',import.meta.url),'utf8'));for(const p of example.patients)p.phone_number='+919000000001';
const demo=normalizePatientData(example);
async function fixture(t,bolna){const dir=await mkdtemp(join(tmpdir(),'medikit-followups-'));t.after(()=>rm(dir,{recursive:true,force:true}));await writeFile(join(dir,'patients.json'),JSON.stringify(demo));return {root:pathToFileURL(dir+'/'),store:createFollowupStore({bolna,root:pathToFileURL(dir+'/')})};}
test('demo profiles share only the test number and schedule stays disabled',()=>{assert.equal(demo.automation_enabled,false);assert.equal(new Set(demo.patients.map(p=>p.id)).size,4);assert.deepEqual([...new Set(demo.patients.map(p=>p.phone))],['+919000000001']);});
test('single reminder excludes the other medicine and passes exact meal and dose context',()=>{const p=demo.patients[0];const data=contextFor(p,p.medicines[0].id);assert.match(data.medication_plan,/before_meals; meal: breakfast/);assert.match(data.medication_plan,/dose_display: One whole tablet/);assert.ok(!data.medication_plan.includes('Metformin'));assert.equal(data.customer_name,p.name_tamil);assert.throws(()=>contextFor(p,'other-patient-medicine'));});
test('shared-phone calls retain separate names, summaries, and execution IDs after restart',async t=>{
  let n=0;const requested=[];
  const bolna={call:async(to,data)=>{requested.push({to,data});return {id:'execution-'+(++n)};},detail:async id=>({status:'completed',transcript:'Transcript '+id,summary:'Summary '+id,duration:20})};
  const {store,root}=await fixture(t,bolna);
  const a=await store.start('TN-P001');await store.sync();
  const b=await store.start('TN-P002');await store.sync();
  const restored=createFollowupStore({bolna,root});const results=await restored.list();
  assert.equal(results[0].patient_id,'TN-P002');assert.equal(results[0].summary,'Summary execution-2');assert.equal(results[1].patient_id,'TN-P001');assert.equal(results[1].summary,'Summary execution-1');assert.notEqual(a.id,b.id);assert.equal(requested[0].to,requested[1].to);assert.equal(requested[1].data.patient_name,demo.patients[1].name);assert.equal(requested[1].data.followup_id,b.id);
});
test('parallel starts place only one call and unknown results block blind retries',async t=>{
  let count=0;const {store}=await fixture(t,{call:async()=>{count++;throw Error('Call status unknown. Check history.');}});
  const result=await Promise.allSettled([store.start('TN-P001'),store.start('TN-P002')]);assert.ok(result.every(r=>r.status==='rejected'));assert.equal(count,1);assert.equal((await store.list())[0].status,'unknown');
});
test('unanswered calls keep the patient identity and never invent a summary',async t=>{
  const {store}=await fixture(t,{call:async()=>({id:'test-call'}),detail:async()=>({status:'no-answer',transcript:'',summary:'',duration:0})});await store.start('TN-P004');await store.sync();const [result]=await store.list();assert.equal(result.patient_name,demo.patients[3].name);assert.equal(result.summary,'');assert.equal(result.status,'no-answer');
});
