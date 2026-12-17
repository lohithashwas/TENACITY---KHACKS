import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {normalizePatientData,medicationResults,EXTRACTION_CATEGORY} from './medicine-results.mjs';
const source=JSON.parse(await readFile(new URL('./data/patients.example.json',import.meta.url),'utf8'));
for(const p of source.patients)p.phone_number='+919000000001';
const patients=normalizePatientData(source).patients;
const record={patient_id:patients[0].id,patient_name_tamil:patients[0].name_tamil,status:'completed',medicines_to_review:patients[0].medicines};
const objective=value=>({objective:value,subjective:null,status:'completed',confidence:1});
const subjective=value=>({subjective:value,status:'completed'});
test('actual patient JSON preserves medicine name, dose, meal timing, and contact',()=>{
  assert.equal(patients[0].id,'TN-P001');assert.equal(patients[0].medicines[0].name,'Pantoprazole');assert.equal(patients[0].medicines[0].dose_display,'One whole tablet');assert.equal(patients[0].medicines[0].timing,'before_meal');assert.equal(patients[0].phone,'+919000000001');
});
test('live-provider synthetic extraction returns per-medicine answers and issue description',async()=>{
  const raw=JSON.parse(await readFile(new URL('./fixtures/medication-extraction.json',import.meta.url),'utf8'));
  const result=medicationResults(record,raw.extracted_data);
  assert.equal(result.medicines[0].medicine_name,'Pantoprazole');assert.equal(result.medicines[0].taken,true);
  assert.equal(result.medicines[1].medicine_name,'Metformin');assert.equal(result.medicines[1].taken,false);
  assert.match(result.issues_description,/nausea/i);assert.equal(result.callback_requested,'yes');assert.equal(result.processing_status,'ready');
});
test('unanswered, identity-unconfirmed, and low-confidence answers never become confirmed taken',()=>{
  const data={[EXTRACTION_CATEGORY]:{patient_confirmed:objective('yes'),medicine_1_status:objective('taken')}};
  assert.equal(medicationResults({...record,status:'no-answer'},data).medicines[0].taken,null);
  assert.equal(medicationResults(record,{}).medicines[0].taken,null);
  data[EXTRACTION_CATEGORY].medicine_1_status.confidence=.2;
  assert.equal(medicationResults(record,data).medicines[0].status,'not_confirmed');
});
test('unasked medicines and missing issues are unknown, not a negative answer',()=>{
  const result=medicationResults(record,{[EXTRACTION_CATEGORY]:{patient_confirmed:objective('yes'),medicine_1_status:objective('not_taken'),medicine_1_answer:subjective('Not yet; dinner has not happened.')}});
  assert.equal(result.medicines[0].taken,false);assert.equal(result.medicines[1].taken,null);assert.equal(result.issues_reported,'not_confirmed');assert.equal(result.issues_description,'Not discussed.');assert.equal(result.processing_status,'processing');
});
