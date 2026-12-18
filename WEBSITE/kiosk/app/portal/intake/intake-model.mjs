// Structured intake only. No diagnosis, disease score, lab ordering or device commands.
export const measurementModules = [
  { id: 'pulse', title: 'Pulse / heart rate', device: 'MAX30102', unit: 'bpm', category: 'Project module' },
  { id: 'spo2', title: 'Oxygen saturation', device: 'MAX30102', unit: '%', category: 'Project module' },
  { id: 'temperature', title: 'Temperature', device: 'MLX90614', unit: '°C / °F', category: 'Project module' },
  { id: 'bp', title: 'Blood pressure', device: 'Digital BP module', unit: 'mmHg', category: 'Project module' },
  { id: 'ecg', title: 'ECG trace', device: 'AD8232 / confirm actual module', unit: 'Waveform + sample rate', category: 'Assistance needed' },
  { id: 'glucose', title: 'Blood glucose', device: 'Validated meter / confirm device', unit: 'mg/dL / mmol/L', category: 'Clinical workflow needed' },
  { id: 'weight', title: 'Weight', device: 'HX711 + load cell', unit: 'kg', category: 'Planned / verify hardware' },
  { id: 'height', title: 'Height', device: 'VL53L1X', unit: 'cm', category: 'Planned / verify hardware' },
  { id: 'image', title: 'Clinical photograph', device: 'OV2640 / ESP camera', unit: 'Consented image', category: 'Clinical workflow needed' },
];
export const followUpModules = ['Digital stethoscope', 'Spirometry', 'Urine analysis', 'Hemoglobin', 'Retinal imaging', 'Fetal monitoring'];
export const urgentOptions = [
  { id: 'breathing', text: 'Severe difficulty breathing or blue/grey lips' },
  { id: 'chest', text: 'Severe or persistent chest pain' },
  { id: 'consciousness', text: 'Collapse, confusion, seizure or difficult to wake' },
  { id: 'stroke', text: 'Sudden face/arm weakness or difficulty speaking' },
  { id: 'bleeding', text: 'Uncontrolled bleeding or a severe allergic reaction' },
  { id: 'child', text: 'A child who is seriously unwell or not responding normally' },
];
export const sources = [
  { name: 'NHS: stomach pain and warning signs', url: 'https://www.nhs.uk/symptoms/stomach-ache/' },
  { name: 'NHS: fever in children', url: 'https://www.nhs.uk/symptoms/fever-in-children/' },
  { name: 'NHS: urgent warning signs in adults and children', url: 'https://www.nhs.uk/conditions/sepsis/' },
  { name: 'NICE: assessment of recent-onset chest pain', url: 'https://www.nice.org.uk/guidance/cg95' },
  { name: 'WHO: AI in health governance', url: 'https://www.who.int/news/item/18-01-2024-who-releases-ai-ethics-and-governance-guidance-for-large-multi-modal-models' },
];
export function ageInMonths(value, unit) {
  if (!['years', 'months'].includes(unit) || String(value).trim() === '') return null;
  const age = Number(value);
  if (!Number.isInteger(age) || age < 0 || age > (unit === 'years' ? 120 : 1440) || unit === 'years' && age === 0) return null;
  return unit === 'years' ? age * 12 : age;
}
export function encounterCautions(form) {
  const ageMonths = ageInMonths(form.age, form.ageUnit);
  const reportedUrgent = (form.urgent || []).filter(id => id === 'reported-emergency' || urgentOptions.some(option => option.id === id));
  return {
    urgent: reportedUrgent.length > 0 || ageMonths !== null && ageMonths < 3 && form.fever === 'yes',
    reasons: [...reportedUrgent, ...(ageMonths !== null && ageMonths < 3 && form.fever === 'yes' ? ['young-infant-fever'] : [])],
    notAssessed: form.urgentAnswer !== 'reviewed',
    pediatric: ageMonths !== null && ageMonths < 216,
  };
}
export function createEncounter(form, encounterId, time = new Date().toISOString()) {
  const ageMonths = ageInMonths(form.age, form.ageUnit);
  if (!form.consent) throw new Error('Confirm that you agree to use this local intake prototype.');
  if (ageMonths === null) throw new Error('Enter age in whole years or months; use months for a baby under one year.');
  if (!['self', 'caregiver'].includes(form.reporter)) throw new Error('Choose who is reporting the symptoms.');
  if (!form.complaint?.trim()) throw new Error('Describe the main health concern.');
  if (!form.confirmed) throw new Error('Review and confirm the recorded details first.');
  const cautions = encounterCautions(form);
  return {
    schemaVersion: 'medikit-intake/1', encounterId, createdAt: time,
    purpose: 'Patient-reported intake; not a diagnosis or test order', clinicalUseValidated: false,
    patientContext: { age: Number(form.age), ageUnit: form.ageUnit, ageMonths, ageGroup: cautions.pediatric ? 'under-18' : 'adult', reporter: form.reporter, preferredLanguage: form.language === 'auto' ? form.detectedLanguage || null : form.language || 'en' },
    patientReported: Object.fromEntries(['complaint', 'duration', 'severity', 'associated', 'conditions', 'medicines', 'allergies', 'fever'].map(key => [key, String(form[key] || '').trim() || null])),
    voiceConversation: form.voiceConversation || null,
    confirmation: { patientConfirmed: true, transcriptionReviewed: true },
    warningScreen: { ...cautions, doesNotExcludeOtherEmergencies: true },
    measurements: [],
    measurementModules: measurementModules.map(module => ({ id: module.id, title: module.title, connection: 'not-verified-for-this-encounter' })),
    diagnosticTestsOrdered: [], clinicalInterpretation: null,
    nextStep: cautions.urgent ? 'Seek immediate professional/emergency help. Do not wait for measurements.' :
      cautions.notAssessed ? 'Urgent warning signs have not been fully checked. Seek professional advice if unwell or uncertain.' :
      'Share this summary with an appropriate healthcare professional. No diagnosis or testing decision has been made.',
    hardwareIntegration: { websiteTransport: 'existing Firebase REST routes', mqtt: 'awaiting topic and payload mapping', readingsImported: false },
    informationSources: sources,
  };
}
