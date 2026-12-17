import {readFile,writeFile,rename,mkdir} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {normalizePatientData,medicationResults} from './medicine-results.mjs';
const terminal=new Set(['completed','no-answer','busy','failed','canceled','cancelled','stopped','error','balance-low']);
export function contextFor(patient, medicineId='all') {
  const medicines=medicineId==='all'?patient.medicines:patient.medicines.filter(m=>m.id===medicineId);
  if(!medicines.length)throw Error('Select a medicine from this patient’s plan.');
  return {patient_id:patient.id,customer_name:patient.name_tamil,patient_name:patient.name,patient_name_tamil:patient.name_tamil,
    medicine_name:medicines.map(m=>m.name_tamil).join(', '),
    medication_plan:medicines.map((m,i)=>`Medicine ${i+1}: ${m.name}; meal_timing: ${m.meal_timing}; meal: ${m.meal}; dose_display: ${m.dose_display}; tablet strength: ${m.dosage?.tablet_strength_mg||'not supplied'} mg; reminder: ${m.reminder_time||'not supplied'} Asia/Kolkata; prescription_verified: ${m.prescription_verified===true}`).join('\n'),
    demo_mode:String(patient.demo_only===true||medicines.some(m=>m.demo_only===true||m.prescription_verified!==true)),followup_scope:medicineId==='all'?'Full daily plan review':'Selected medicine only'};
}
export function createFollowupStore({bolna,root=new URL('./data/',import.meta.url)}={}) {
  let records=[],loaded=false,gate=Promise.resolve(),syncing=null,lastSync=0;
  const file=new URL('followups.json',root),temp=new URL('followups.tmp',root);
  async function load(){if(loaded)return;await mkdir(root,{recursive:true});try{records=JSON.parse(await readFile(file,'utf8'));}catch(e){if(e.code!=='ENOENT')throw e;}loaded=true;}
  function exclusive(task){const result=gate.then(task);gate=result.catch(()=>{});return result;}
  async function save(){await writeFile(temp,JSON.stringify(records,null,2),'utf8');await rename(temp,file);}
  async function patients(){let text;try{text=await readFile(new URL('patients.json',root),'utf8');}catch(error){if(error.code!=='ENOENT')throw error;text=await readFile(new URL('patients.example.json',root),'utf8');}return normalizePatientData(JSON.parse(text));}
  return {
    patients,
    async list(){await gate;await load();return structuredClone(records).reverse();},
    async start(patientId,medicineId='all') {return exclusive(async()=>{
      await load();const data=await patients();const patient=data.patients.find(p=>p.id===patientId);
      if(!patient)throw Error('Patient not found.');
      if(!/^\+[1-9]\d{7,14}$/.test(patient.phone||''))throw Error('Set a valid patient phone number in data/patients.json before calling.');
      if(records.some(r=>r.patient_id===patient.id&&r.result?.opt_out_requested==='yes'))throw Error('This patient requested no further calls. Review the opt-out before attempting contact.');
      if(records.some(r=>!terminal.has(r.status)&&!['rejected'].includes(r.status)))throw Error('Finish the current call, or resolve its status, before starting another.');
      const variables=contextFor(patient,medicineId),id=randomUUID();
      const medicines=medicineId==='all'?patient.medicines:patient.medicines.filter(m=>m.id===medicineId);
      if(medicines.length>2)throw Error('This version supports up to two medicines in a call. Select a single medicine or extend extraction slots.');
      const record={id,patient_id:patient.id,patient_name:patient.name,patient_name_tamil:patient.name_tamil,phone:patient.phone,medicine_id:medicineId,medicines_to_review:structuredClone(medicines),medicine_plan:variables.medication_plan,created_at:new Date().toISOString(),status:'submitting',execution_id:null,summary:'',transcript:'',extracted_data:null};
      record.result=medicationResults(record,null);
      records.push(record);await save();
      try{const result=await bolna.call(patient.phone,{...variables,followup_id:id});record.execution_id=result.id||null;record.status=record.execution_id?'queued':'unknown';record.error=record.execution_id?'':'Accepted without an execution ID. Check Bolna Call History; do not retry blindly.';}
      catch(error){record.status=/status unknown/i.test(error.message)?'unknown':'rejected';record.error=error.message;await save();throw error;}
      record.result=medicationResults(record,null);await save();lastSync=0;return structuredClone(record);
    });},
    async sync(){
      if(syncing)return syncing;if(Date.now()-lastSync<12000)return;
      syncing=exclusive(async()=>{await load();let changed=false;
        for(const r of records){
          if(!r.execution_id || (terminal.has(r.status)&&r.finalized))continue;
          try{const call=await bolna.detail(r.execution_id);r.status=call.status;r.transcript=call.transcript;r.summary=call.summary;r.extracted_data=call.extractedData;r.duration=call.duration;r.reason=call.reason;r.error=call.error;r.updated_at=new Date().toISOString();
            // Completed calls may receive summaries a little later. Keep polling until present.
            r.result=medicationResults(r,call.extractedData);delete r.sync_error;
            r.finalized=terminal.has(call.status)&&(call.status!=='completed'||(!!call.summary&&r.result.processing_status==='ready'));changed=true;
          }catch(error){r.sync_error=error.message;changed=true;}
        }
        if(changed)await save();lastSync=Date.now();
      }).finally(()=>{syncing=null;});return syncing;
    },
    async reconcile(id,executionId){return exclusive(async()=>{await load();const r=records.find(r=>r.id===id);if(!r)throw Error('Follow-up not found.');if(!['unknown','submitting'].includes(r.status))throw Error('This follow-up already has a known state.');const call=await bolna.detail(executionId);if(call.to!==r.phone)throw Error('Call phone number does not match this follow-up.');r.execution_id=executionId;r.status=call.status;r.summary=call.summary;r.transcript=call.transcript;r.error=call.error;r.extracted_data=call.extractedData;r.result=medicationResults(r,call.extractedData);await save();return r;});}
  };
}
