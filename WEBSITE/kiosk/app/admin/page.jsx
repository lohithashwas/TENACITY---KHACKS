'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import { assessSensor, advanceHealth, ranges } from './sensor-health.mjs';
import AutoCareWorkspace from './autocare/workspace';
import './admin.css';

const initialHealth = { state: 'checking', good: 0, bad: 0 };
const labels = { checking: 'Confirming sensor status', healthy: 'Within expected ranges', fault: 'Sensor fault detected', unavailable: 'Monitoring unavailable' };
function measurementTime(value) {
  if (value === null || value === undefined || value === '') return null;
  const numeric = Number(value);
  const date = new Date(Number.isFinite(numeric) ? (numeric < 1e12 ? numeric * 1000 : numeric) : value);
  return Number.isFinite(date.getTime()) ? date : null;
}

export default function AdminPage() {
  const router = useRouter();
  const [authorized, setAuthorized] = useState(false);
  const [data, setData] = useState(null);
  const [health, setHealth] = useState(initialHealth);
  const healthRef = useRef(initialHealth);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [paused, setPaused] = useState(false);
  const [history, setHistory] = useState([]);
  const [events, setEvents] = useState([]);
  const [filter, setFilter] = useState('all');
  const [metric, setMetric] = useState('inaVoltage');
  const [sound, setSound] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [checks, setChecks] = useState({});
  const [storageMessage, setStorageMessage] = useState('');
  const [now, setNow] = useState(Date.now());
  const audio = useRef(null);
  const activeRequest = useRef(null);
  const mounted = useRef(false);

  useEffect(() => {
    mounted.current = true;
    try {
      const session = JSON.parse(localStorage.getItem('medikit-session') || 'null');
      if (session?.role !== 'admin') { router.replace('/signin?role=admin'); return; }
      setAuthorized(true);
      const saved = JSON.parse(localStorage.getItem('medikit-admin-maintenance-patient_001') || '{}');
      if (saved && typeof saved === 'object' && !Array.isArray(saved)) setChecks(saved);
    } catch { router.replace('/signin?role=admin'); }
    return () => { mounted.current = false; activeRequest.current?.abort(); audio.current?.close().catch(() => {}); };
  }, [router]);

  const addEvent = useCallback((message) => setEvents(previous => [{ at: new Date().toISOString(), message }, ...previous].slice(0, 50)), []);
  const refresh = useCallback(async () => {
    if (activeRequest.current) return;
    const controller = new AbortController(); activeRequest.current = controller; setBusy(true);
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch('/api/sensor-health', { cache: 'no-store', signal: controller.signal });
      const next = await response.json();
      if (!response.ok) throw new Error(next.error || 'Sensor feed unavailable.');
      if (!mounted.current) return;
      if (next.patientId !== 'patient_001') throw new Error('Patient identity mismatch.');
      const timestamp = measurementTime(next.updatedAt);
      const stale = timestamp && (Date.now() - timestamp.getTime() > 30000 || timestamp.getTime() - Date.now() > 30000);
      const assessment = stale ? { state: 'unavailable', reasons: ['Device timestamp is stale or ahead of this clock.'] } : assessSensor(next);
      const state = advanceHealth(healthRef.current, assessment);
      if (state.state !== healthRef.current.state) { addEvent(labels[state.state]); setAcknowledged(false); }
      healthRef.current = state; setHealth(state); setData(next); setError(assessment.state === 'unavailable' ? assessment.reasons.join(' · ') : '');
      if (assessment.state !== 'unavailable') setHistory(previous => [...previous, { ...next, observedAt: new Date().toISOString(), status: assessment.state }].slice(-100));
    } catch (failure) {
      if (!mounted.current) return;
      if (healthRef.current.state !== 'unavailable') addEvent('Sensor connection unavailable');
      healthRef.current = { state: 'unavailable', good: 0, bad: 0 }; setHealth(healthRef.current); setData(null);
      setError(failure.name === 'AbortError' ? 'Sensor request timed out.' : failure.message);
    } finally { clearTimeout(timeout); activeRequest.current = null; if (mounted.current) setBusy(false); }
  }, [addEvent]);

  useEffect(() => {
    if (!authorized || paused) return;
    refresh(); const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [authorized, paused, refresh]);
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer); }, []);

  const measured = measurementTime(data?.updatedAt);
  const stale = measured && (now - measured.getTime() > 30000 || measured.getTime() - now > 30000);
  const state = paused ? 'paused' : stale ? 'unavailable' : health.state;
  useEffect(() => {
    if (!sound || acknowledged || state !== 'fault') return;
    const beep = () => {
      const context = audio.current; if (!context || context.state !== 'running') return;
      const oscillator = context.createOscillator(); const gain = context.createGain();
      oscillator.frequency.value = 740; gain.gain.value = 0.08;
      oscillator.connect(gain); gain.connect(context.destination); oscillator.start(); oscillator.stop(context.currentTime + 0.18);
    };
    beep(); const timer = setInterval(beep, 2000); return () => clearInterval(timer);
  }, [state, sound, acknowledged]);

  const toggleSound = async () => {
    if (sound) { setSound(false); return; }
    try { const Audio = window.AudioContext || window.webkitAudioContext; audio.current ||= new Audio(); await audio.current.resume(); setSound(true); }
    catch { setStorageMessage('Sound is unavailable in this browser. Visual alerts remain active.'); }
  };
  const toggleCheck = (label) => {
    const next = { ...checks, [label]: checks[label] ? null : new Date().toISOString() }; setChecks(next);
    try { localStorage.setItem('medikit-admin-maintenance-patient_001', JSON.stringify(next)); setStorageMessage('Checklist saved on this browser.'); }
    catch { setStorageMessage('Checklist could not be saved; changes last for this visit only.'); }
    addEvent(`${label}: ${next[label] ? 'checked' : 'unchecked'}`);
  };
  const exportReadings = () => {
    const csv = ['observed_at,patient_id,voltage_V,current_mA,power_mW,status', ...history.map(row => [row.observedAt, 'patient_001', row.inaVoltage, row.inaCurrent, row.inaPower, row.status].join(','))].join('\r\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a'); link.href = url; link.download = 'patient_001-sensor-readings.csv'; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); addEvent('Exported sensor readings');
  };
  if (!authorized) return <main className="admin-loading">Opening Admin workspace…</main>;
  const assessment = assessSensor(data);
  const selected = ranges.find(item => item.key === metric);
  const recent = history.slice(-30);
  const values = recent.map(item => item[metric]);
  const low = Math.min(selected.min, ...values) - 0.05;
  const high = Math.max(selected.max, ...values) + 0.05;
  const points = values.map((value, index) => `${20 + index * 560 / Math.max(values.length - 1, 1)},${150 - (value - low) / (high - low) * 130}`).join(' ');
  const shownRows = history.filter(row => filter === 'all' || row.status === filter).slice(-20).reverse();
  return <main className="admin-page professional-admin">
    <aside className="admin-sidebar"><Link href="/" className="admin-brand">M<span>+</span> <b>MEDIKET</b></Link><span className="admin-kicker">ADMIN WORKSPACE</span><nav><a href="#dashboard"><span>◈</span> Dashboard</a><a href="#caregrid"><span>▦</span> Demand heatmap</a><a href="#patient-queue"><span>▤</span> Patient queue</a><a href="#doctor-pool"><span>♧</span> Doctor availability</a><a href="#analytics"><span>⌁</span> Analytics</a><a href="#emergency-monitor"><span>⊕</span> Response monitor</a><a href="#overview"><span>⚙</span> Device telemetry</a></nav><div className="admin-sidebar-bottom"><span className="admin-live-dot" /> Network operations<p>MEDIKET healthcare coordination</p><button onClick={() => { localStorage.removeItem('medikit-session'); router.push('/signin?role=admin'); }}>Sign out ↗</button></div></aside>
    <div className="admin-content"><header className="admin-header"><div><span className="admin-kicker">WORKSPACE / OVERVIEW</span><h1>Healthcare operations</h1><p>A clear view of patient demand, clinical capacity and connected care.</p></div><span className="admin-badge">Administrator</span></header>
      <AutoCareWorkspace />
      <section className="admin-toolbar" id="overview"><div><span className="admin-live-dot" /><b>patient_001</b><span>users/patient_001/vitals/latest</span></div><div><button onClick={() => { setPaused(value => !value); addEvent(paused ? 'Monitoring resumed' : 'Monitoring paused'); }}>{paused ? 'Resume monitoring' : 'Pause monitoring'}</button><button disabled={busy || paused} onClick={refresh}>{busy ? 'Refreshing…' : 'Refresh now'}</button><button className="admin-primary" disabled={!history.length} onClick={exportReadings}>Export CSV ↓</button></div></section>
      <section className={`admin-status ${state}`} aria-live="polite"><div className="admin-status-symbol">{state === 'healthy' ? '✓' : state === 'fault' ? '!' : '◌'}</div><div><span className="admin-kicker">SENSOR STATUS</span><h2>{paused ? 'Monitoring paused' : labels[state]}</h2><p>{paused ? 'Displayed values are from the last request. Resume to check the device.' : error || (stale ? 'Device timestamp is stale or ahead of this clock.' : assessment.reasons.join(' · ')) || 'Three consecutive successful polls confirm status. These are hardware checks.'}</p></div><div className="admin-status-actions"><button onClick={toggleSound}>{sound ? 'Mute sound' : 'Enable alert sound'}</button>{state === 'fault' && <button disabled={acknowledged} onClick={() => { setAcknowledged(true); addEvent('Sensor fault acknowledged'); }}>{acknowledged ? 'Acknowledged' : 'Acknowledge alert'}</button>}</div></section>
      <section className="admin-metrics" id="telemetry">{ranges.map(item => <article key={item.key}><span className="admin-kicker">{item.label}</span><div className="admin-value">{data?.[item.key] == null ? '—' : data[item.key].toFixed(3)} <small>{item.unit}</small></div><span className={`admin-range ${data?.[item.key] != null && (data[item.key] < item.min || data[item.key] > item.max) ? 'out' : ''}`}>Expected {item.min.toFixed(2)}–{item.max.toFixed(2)} {item.unit}</span></article>)}<article><span className="admin-kicker">Connection</span><div className="admin-connection">{paused ? 'Paused' : error || stale ? 'Needs attention' : data ? 'Connected' : 'Connecting…'}</div><p>Last fetched: {data ? new Date(data.fetchedAt).toLocaleTimeString() : '—'}</p><p>Measured: {measured ? measured.toLocaleString() : 'Unknown timestamp'}</p><p>{data?.identityReported ? 'Patient ID confirmed by feed' : 'Patient selected by source path'}</p></article></section>
      <div className="admin-two-col"><section className="admin-panel"><div className="admin-panel-heading"><div><span className="admin-kicker">LIVE TELEMETRY</span><h2>Sensor trend</h2></div><select aria-label="Trend metric" value={metric} onChange={event => setMetric(event.target.value)}>{ranges.map(item => <option key={item.key} value={item.key}>{item.label} ({item.unit})</option>)}</select></div>{recent.length > 1 ? <><div className="admin-chart-label"><span>{high.toFixed(2)} {selected.unit}</span><span>Last {recent.length} polls</span></div><svg className="admin-chart" viewBox="0 0 600 170" role="img" aria-label={`${selected.label} trend across the last ${recent.length} polls`}><path d="M20 20H580 M20 85H580 M20 150H580" stroke="var(--line)" strokeDasharray="4 6" /><polyline points={points} fill="none" stroke="var(--green)" strokeWidth="3" /></svg><div className="admin-chart-label"><span>{low.toFixed(2)} {selected.unit}</span><span>Oldest → newest</span></div></> : <div className="admin-empty">Waiting for two complete sensor readings.</div>}<p className="admin-caption">Polled every 2 seconds while this page is open. Polls may repeat a device sample; freshness is unknown without a device timestamp.</p></section>
      <section className="admin-panel" id="maintenance"><span className="admin-kicker">DEVICE CARE</span><h2>Maintenance checklist</h2><p className="admin-caption">Manual checks for patient_001. Saved only in this browser.</p>{['Inspect power and cable connections', 'Check INA219 sensor wiring', 'Confirm patient device assignment', 'Review voltage, current and power'].map(label => <label className="admin-check" key={label}><input type="checkbox" checked={Boolean(checks[label])} onChange={() => toggleCheck(label)} /><span>{label}{checks[label] && <small>Checked {new Date(checks[label]).toLocaleString()}</small>}</span></label>)}<p className="admin-caption" role="status">{storageMessage}</p></section></div>
      <section className="admin-panel" id="readings"><div className="admin-panel-heading"><div><span className="admin-kicker">THIS VISIT · {history.length} / 100 POLLS</span><h2>Reading history</h2></div><select aria-label="Filter readings" value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All readings</option><option value="fault">Outside range</option><option value="healthy">Within range</option></select></div><div className="admin-table-scroll"><table><thead><tr><th>Observed at</th><th>Patient</th><th>Voltage · V</th><th>Current · mA</th><th>Power · mW</th><th>Range check</th></tr></thead><tbody>{shownRows.map((row, index) => <tr key={`${row.observedAt}-${index}`}><td>{new Date(row.observedAt).toLocaleTimeString()}</td><td>patient_001</td>{ranges.map(item => <td key={item.key}>{row[item.key].toFixed(3)}</td>)}<td><span className={`admin-pill ${row.status}`}>{row.status === 'healthy' ? 'Within range' : 'Outside range'}</span></td></tr>)}</tbody></table>{!shownRows.length && <div className="admin-empty">No readings match this view.</div>}</div><p className="admin-caption">Showing up to 20 rows; CSV includes all {history.length} retained polls. History clears when you leave or reload.</p></section>
      <section className="admin-panel" id="activity"><span className="admin-kicker">SESSION ACTIVITY</span><h2>Monitoring & maintenance log</h2>{events.length ? <ul className="admin-events">{events.map((event, index) => <li key={`${event.at}-${index}`}><time>{new Date(event.at).toLocaleTimeString()}</time><span>{event.message}</span></li>)}</ul> : <p className="admin-caption">Status changes and actions will appear here. Up to 50 events are kept during this visit.</p>}</section>
      <footer className="admin-footer">MEDIKET OPERATIONS <span>Expected electrical ranges come from your supplied monitor configuration.</span></footer>
    </div>
  </main>;
}
