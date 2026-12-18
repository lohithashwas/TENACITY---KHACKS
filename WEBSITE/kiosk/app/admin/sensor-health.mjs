export const ranges = [
  { key: 'inaVoltage', label: 'Voltage', unit: 'V', min: 3.2, max: 3.35 },
  { key: 'inaCurrent', label: 'Current', unit: 'mA', min: 0.4, max: 1.2 },
  { key: 'inaPower', label: 'Power', unit: 'mW', min: 1.2, max: 4 }
];

export function sensorNumber(value) {
  if ((typeof value !== 'number' && typeof value !== 'string') || String(value).trim() === '') return null;
  return Number.isFinite(Number(value)) ? Number(value) : null;
}

export function assessSensor(data) {
  if (!data || ranges.some(({ key }) => sensorNumber(data[key]) === null)) return { state: 'unavailable', reasons: ['Complete INA219 telemetry is unavailable.'] };
  const reasons = ranges.flatMap(({ key, label, min, max }) => {
    const value = sensorNumber(data[key]);
    return value < min ? [`${label} below expected range`] : value > max ? [`${label} above expected range`] : [];
  });
  return { state: reasons.length ? 'fault' : 'healthy', reasons };
}

export function advanceHealth(previous, assessment) {
  if (assessment.state === 'unavailable') return { state: 'unavailable', good: 0, bad: 0 };
  const good = assessment.state === 'healthy' ? previous.good + 1 : 0;
  const bad = assessment.state === 'fault' ? previous.bad + 1 : 0;
  return { good, bad, state: bad >= 3 ? 'fault' : good >= 3 ? 'healthy' : previous.state === 'fault' ? 'fault' : 'checking' };
}
