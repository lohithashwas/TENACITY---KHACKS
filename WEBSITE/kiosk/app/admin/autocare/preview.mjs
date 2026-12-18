export function isCampusPreview(value) {
  return value?.preview === true && value.mode === 'demo' && value.workerHealthy === false
    && ['facilities', 'doctors', 'queue', 'assignments', 'demand', 'forecasts'].every(key => Array.isArray(value[key]));
}

export async function loadCampusPreview(signal) {
  const response = await fetch('/data/campus-operations.json', { cache: 'no-store', signal });
  if (!response.ok) throw new Error('Campus preview unavailable.');
  const value = await response.json();
  if (!isCampusPreview(value)) throw new Error('Invalid campus preview.');
  return value;
}
