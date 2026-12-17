export const EXTRACTION_CATEGORY='Medikit Medication Follow-up';
export {normalizePatientData} from './patients.mjs';
const textOf=value=>typeof value==='string'?value:JSON.stringify(value);
function valueOf(entry){if(entry==null)return null;if(typeof entry!=='object')return entry;if(entry.status==='skipped')return null;return entry.objective?.value??entry.objective?.answer??entry.objective??entry.subjective??entry.value??null;}
export function medicationResults(record,extracted){
  const category=extracted?.[EXTRACTION_CATEGORY]||{};
  const terminal=['completed','no-answer','busy','failed','canceled','cancelled','stopped','error','balance-low'].includes(record.status);
  const identity=valueOf(category.patient_confirmed);
  const allowed=record.status==='completed'&&identity==='yes';
  const required=['patient_confirmed','medicine_1_status','medicine_1_answer','issues_reported','issues_description','callback_requested'];
  if((record.medicines_to_review||[]).length>1)required.push('medicine_2_status','medicine_2_answer');
  const complete=required.every(k=>category[k]&&['completed','skipped'].includes(category[k].status));
  const result={patient_id:record.patient_id,patient_name:record.patient_name_tamil||record.patient_name,patient_confirmed:identity||'not_confirmed',
    medicines:(record.medicines_to_review||[]).map((m,i)=>{
      const status=valueOf(category[`medicine_${i+1}_status`]);
      const confidence=category[`medicine_${i+1}_status`]?.confidence;
      const reported=allowed&&(confidence==null||confidence>=0.75)&&['taken','not_taken'].includes(status)?status:'not_confirmed';
      return {medicine_id:m.id,medicine_name:m.name,meal_timing:m.meal_timing,meal:m.meal,dose_display:m.dose_display,status:reported,taken:reported==='taken'?true:reported==='not_taken'?false:null,
        answer_description:allowed?textOf(valueOf(category[`medicine_${i+1}_answer`])||'No explicit answer recorded.'):'Patient identity or medicine answer not confirmed.'};
    }),
    issues_reported:allowed?(valueOf(category.issues_reported)||'not_confirmed'):'not_confirmed',
    issues_description:allowed?textOf(valueOf(category.issues_description)||'Not discussed.'):'Not confirmed.',
    callback_requested:allowed?(valueOf(category.callback_requested)||'not_confirmed'):'not_confirmed',
    opt_out_requested:valueOf(category.opt_out_requested)||'not_confirmed',
    processing_status:!terminal?'call_in_progress':record.status!=='completed'?'no_conversation':complete?'ready':'processing',
    needs_review:true};
  return result;
}
