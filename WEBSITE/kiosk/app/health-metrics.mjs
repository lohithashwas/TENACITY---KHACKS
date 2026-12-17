export function calculateBmi(heightCm, weightKg) {
  const height = Number(heightCm), weight = Number(weightKg);
  if (!Number.isFinite(height) || !Number.isFinite(weight) || height < 30 || height > 300 || weight < 1 || weight > 700) return null;
  return weight / ((height / 100) ** 2);
}

export function derivedVitals(vitals = {}) {
  const finite = value => typeof value === 'number' && Number.isFinite(value);
  const match = typeof vitals?.bloodPressure === 'string' ? vitals.bloodPressure.trim().match(/^(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)$/) : null;
  const systolic = match ? Number(match[1]) : null, diastolic = match ? Number(match[2]) : null;
  const validBp = systolic > diastolic && diastolic > 0 && systolic < 350;
  const heart = finite(vitals?.heartRate) && vitals.heartRate > 0 && vitals.heartRate <= 350;
  const temp = finite(vitals?.temperature) && vitals.temperature >= 50 && vitals.temperature <= 130;
  return [
    {label:'Pulse pressure',value:validBp?systolic-diastolic:null,unit:'mmHg',decimals:0,note:'Systolic minus diastolic pressure.',source:vitals?.bpRecordedAt},
    {label:'Mean arterial pressure',value:validBp?diastolic+(systolic-diastolic)/3:null,unit:'mmHg',decimals:1,estimated:true,note:'Approximation: diastolic + pulse pressure ÷ 3. Accuracy varies with heart rate and waveform; not a measured MAP.',source:vitals?.bpRecordedAt},
    {label:'Average beat interval',value:heart?60000/vitals.heartRate:null,unit:'ms',decimals:0,note:'60,000 ÷ heart rate. Average timing only; not measured ECG intervals or heart-rate variability.',source:vitals?.updatedAt},
    {label:'Temperature in Celsius',value:temp?(vitals.temperature-32)*5/9:null,unit:'°C',decimals:1,note:'Converted from the device temperature in °F.',source:vitals?.temperatureRecordedAt}
  ];
}
