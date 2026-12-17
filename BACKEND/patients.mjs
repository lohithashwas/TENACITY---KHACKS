export function normalizePatientData(data){
  return {...data,patients:data.patients.map(p=>({...p,id:p.patient_id||p.id,name:p.name_english||p.name,name_tamil:p.name_tamil||p.name,phone:p.phone_number||p.phone,
    medicines:(p.medicine_details||p.medicines||[]).map((m,i)=>({...m,id:m.id||`${p.patient_id||p.id}-med-${i+1}`,name:m.medicine_name||m.name,name_tamil:m.name_tamil||m.medicine_name||m.name,
      timing:m.meal_timing==='before_meals'?'before_meal':m.meal_timing==='after_meals'?'after_meal':m.timing,meal_timing:m.meal_timing||(m.timing==='before_meal'?'before_meals':'after_meals'),dose_display:m.dosage?.dose_display||m.dose_display||'Dose not supplied'}))}))};
}
