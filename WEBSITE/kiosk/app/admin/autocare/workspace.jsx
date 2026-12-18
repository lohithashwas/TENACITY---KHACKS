'use client';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import Caregrid from './caregrid';
import OperationsDashboard from './dashboard';
import { loadCampusPreview } from './preview.mjs';
import './workspace.css';

const tabs = [['overview', 'Overview'], ['queue', 'Live patient queue'], ['doctors', 'Doctor pool'], ['caregrid', 'CAREGRID'], ['allocation', 'Smart allocation'], ['forecast', 'Demand forecast'], ['emergency', 'Emergency monitoring'], ['consultation', 'Doctor consultation']];
const words = value => value?.replaceAll('_', ' ') || '—';
const time = value => value ? new Date(value).toLocaleTimeString() : '—';
async function authHeaders() {
  // Bind the existing application's verified identity provider here; no second login store.
  const token = await window.medikitAuth?.getIdToken?.();
  return token ? { Authorization: `Bearer ${token}` } : {};
}
function Table({ columns, rows, empty = 'No records in this view.' }) {
  return <div className="admin-table-scroll"><table><thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{rows.map((cells, index) => <tr key={index} className={cells[0]?.props?.['data-emergency'] ? 'ac-emergency-row' : ''}>{cells.map((cell, i) => <td key={i}>{cell}</td>)}</tr>)}</tbody></table>{!rows.length && <p className="admin-empty">{empty}</p>}</div>;
}
export default function AutoCareWorkspace({ doctorView = false }) {
  const [tab, setTab] = useState(doctorView ? 'consultation' : 'overview');
  const [data, setData] = useState(null); const [error, setError] = useState(''); const [connected, setConnected] = useState(false);
  const [sample, setSample] = useState(false);
  const [busy, setBusy] = useState(false); const [message, setMessage] = useState('');
  const [region, setRegion] = useState('all'); const [district, setDistrict] = useState('all'); const [facilityId, setFacilityId] = useState('all');
  const [facilityType, setFacilityType] = useState('all'); const [speciality, setSpeciality] = useState('all'); const [urgency, setUrgency] = useState('all'); const [status, setStatus] = useState('all'); const [range, setRange] = useState('all');
  const [selected, setSelected] = useState(null); const [doctorId, setDoctorId] = useState(''); const [notes, setNotes] = useState(''); const [plan, setPlan] = useState('');
  const selectFacility = useCallback(id => setSelected(id), []);
  useEffect(() => {
    let disposed = false; let retry; let controller;
    const connect = async () => {
      controller = new AbortController();
      try {
        const response = await fetch('/api/autocare?stream=1', { headers: await authHeaders(), signal: controller.signal, cache: 'no-store' });
        if (!response.ok) {
          if (!doctorView && [404, 501].includes(response.status)) {
            const preview = await loadCampusPreview(controller.signal);
            if (!disposed) { setData(preview); setSample(true); setConnected(false); setError(''); }
            return;
          }
          const problem = await response.json().catch(() => ({})); throw new Error(problem.error || 'AUTOCARE unavailable.');
        }
        const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = '';
        while (!disposed) {
          const { value, done } = await reader.read(); if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let end;
          while ((end = buffer.indexOf('\n\n')) !== -1) {
            const frame = buffer.slice(0, end); buffer = buffer.slice(end + 2);
            const line = frame.split('\n').find(item => item.startsWith('data: ')); if (!line) continue;
            const next = JSON.parse(line.slice(6));
            if (!disposed) {
              if (next.error) { setError(next.error); setConnected(false); }
              else { setData(next); setSample(false); setConnected(true); setError(''); }
            }
          }
        }
      } catch (failure) { if (!disposed) { setError(failure.message); setConnected(false); } }
      if (!disposed) { setConnected(false); retry = setTimeout(connect, 2000); }
    };
    connect(); return () => { disposed = true; clearTimeout(retry); controller?.abort(); };
  }, [doctorView]);
  const command = async (type, payload = {}) => {
    if (sample) { setMessage('Connect the allocation API to perform consultation actions.'); return; }
    setBusy(true); setMessage('');
    try {
      const eventId = `ui-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      const response = await fetch('/api/autocare', { method: 'POST', headers: { 'Content-Type': 'application/json', ...await authHeaders() }, body: JSON.stringify({ eventId, type, payload }), signal: AbortSignal.timeout(15000) });
      const next = await response.json(); if (!response.ok) throw new Error(next.error || 'Command failed');
      if (type === 'video') {
        setMessage('Secure consultation session created.');
        // Render the expiring URL as an explicit link instead of opening a blocked popup.
        setVideo(next);
      } else { setData(next); setMessage(type === 'simulate' ? 'Synthetic assessment received; automatic allocation processed.' : type === 'reset-demo' ? 'Demo workspace reset.' : 'Consultation update saved.'); }
    } catch (failure) { setMessage(failure.message); } finally { setBusy(false); }
  };
  const [video, setVideo] = useState(null);
  useEffect(() => { setVideo(null); setNotes(''); setPlan(''); }, [doctorId]);
  const facilities = (data?.facilities || []).filter(f => (region === 'all' || f.region === region) && (district === 'all' || f.district === district) && (facilityId === 'all' || f.id === facilityId) && (facilityType === 'all' || f.type === facilityType));
  const facilityIds = new Set(facilities.map(f => f.id));
  const queue = (data?.queue || []).filter(q => facilityIds.has(q.facilityId) && (speciality === 'all' || q.speciality === speciality) && (urgency === 'all' || q.urgency === urgency) && (range === 'all' || data.now - q.arrivedAt <= Number(range) * 3600000)).sort((a, b) => ({ EMERGENCY: 1, URGENT: 2, REVIEW: 2, ROUTINE: 3, LOW: 4 }[a.urgency] - { EMERGENCY: 1, URGENT: 2, REVIEW: 2, ROUTINE: 3, LOW: 4 }[b.urgency]) || a.arrivedAt - b.arrivedAt);
  const doctors = (data?.doctors || []).filter(d => facilityIds.has(d.facilityId) && (speciality === 'all' || d.speciality === speciality) && (status === 'all' || d.status === status));
  const assignments = (data?.assignments || []).filter(a => queue.some(q => q.id === a.queueId));
  const emergencies = (data?.emergencies || []).filter(e => queue.some(q => q.id === e.queueId));
  const activeQueue = queue.filter(q => !['COMPLETED', 'SELF_CARE'].includes(q.status));
  const waitingQueue = queue.filter(q => ['WAITING', 'REASSIGNMENT_REQUIRED'].includes(q.status));
  const name = id => data?.doctors.find(d => d.id === id)?.name || 'Unassigned';
  const facilityName = id => data?.facilities.find(f => f.id === id)?.name || id;
  const demo = data?.mode === 'demo';
  const canAct = connected && !busy && !!data?.workerHealthy;
  const consultationDoctor = doctorId || data?.doctors[0]?.id;
  const ownAssignments = (data?.assignments || []).filter(a => a.doctorId === consultationDoctor && ['DOCTOR_NOTIFIED', 'AWAITING_CONSULTATION', 'IN_CONSULTATION'].includes(a.status));
  const selection = facilities.find(f => f.id === selected);
  const options = (values, setter, value, label) => <label>{label}<select value={value} onChange={e => setter(e.target.value)}><option value="all">All</option>{[...new Set(values)].map(item => <option key={item} value={item}>{words(item)}</option>)}</select></label>;
  if (!doctorView) return <OperationsDashboard data={data} connected={connected} error={error} busy={busy} command={command} message={message} sample={sample}/>;
  return <section id="autocare" className="admin-panel ac-workspace">
    <div className="ac-title"><div><span className="admin-kicker">AUTONOMOUS HEALTHCARE COORDINATION</span><h2>MEDIKIT AUTOCARE<span>Care, connected.</span></h2></div><span className={`ac-stream ${connected ? 'online' : ''}`}>{connected ? '● Live updates' : '○ Reconnecting'}</span></div>
    <div className="ac-notice"><b>{demo ? 'DEMO DATA' : data ? 'LIVE INTEGRATION' : 'CONNECTING'}</b> {demo ? 'Fictional doctors, facilities and patient assessments. Allocation and consultations are simulated; no emergency service is contacted.' : 'Uses verified server identity and configured service adapters. External acknowledgement is tracked separately from delivery.'}</div>
    {error && <p className="ac-warning" role="alert">{error} Displayed data may be stale. No new assignment success is assumed.</p>}
    {data && !data.workerHealthy && <p className="ac-warning" role="alert">Allocation worker is unavailable or starting. Timeout handling cannot be confirmed. Follow the configured local emergency response procedure.</p>}
    <nav className="ac-tabs" aria-label="AUTOCARE sections">{tabs.filter(([key]) => !doctorView || ['consultation', 'emergency'].includes(key)).map(([key, label]) => <button key={key} aria-pressed={tab === key} onClick={() => setTab(key)}>{label}</button>)}</nav>
    {!doctorView && <div className="ac-filters">
      {options((data?.facilities || []).map(f => f.region), setRegion, region, 'Region')}{options((data?.facilities || []).map(f => f.district), setDistrict, district, 'District')}
      <label>Facility<select value={facilityId} onChange={e => setFacilityId(e.target.value)}><option value="all">All facilities</option>{data?.facilities.map(f => <option value={f.id} key={f.id}>{f.name}</option>)}</select></label>
      {options(['PHC', 'CHC', 'HOSPITAL'], setFacilityType, facilityType, 'Facility type')}{options((data?.doctors || []).map(d => d.speciality), setSpeciality, speciality, 'Speciality')}{options(['EMERGENCY', 'URGENT', 'ROUTINE', 'REVIEW', 'LOW'], setUrgency, urgency, 'Urgency')}{options(['AVAILABLE', 'BUSY', 'OFF_DUTY', 'UNAVAILABLE', 'RESERVED', 'CONNECTION_LOST'], setStatus, status, 'Doctor availability')}
      <label>Arrivals<select value={range} onChange={e => setRange(e.target.value)}><option value="all">All recorded</option><option value="1">Last hour</option><option value="24">Last 24 hours</option></select></label>
    </div>}
    {demo && !doctorView && <div className="ac-sim"><b>Simulation controls</b>{[['routine', 'Routine arrival'], ['urgent', 'Urgent arrival'], ['emergency', 'Emergency arrival'], ['uncertain', 'Uncertain assessment'], ['burst', '12-patient burst']].map(([scenario, label]) => <button disabled={!canAct} key={scenario} onClick={() => command('simulate', { scenario })}>{label}</button>)}<button disabled={!canAct} onClick={() => command('reset-demo')}>Reset demo</button></div>}
    <p className="admin-caption" role="status">{message}</p>
    {tab === 'overview' && <><div className="ac-stat-grid">{[['Active patients', activeQueue.length], ['Available doctors', doctors.filter(d => d.status === 'AVAILABLE').length], ['Busy / reserved', doctors.filter(d => ['BUSY', 'RESERVED'].includes(d.status)).length], ['Active emergencies', emergencies.filter(e => e.status === 'ACTIVE').length], ['Urgent / review waiting', waitingQueue.filter(q => ['URGENT', 'REVIEW'].includes(q.urgency)).length], ['Routine waiting', waitingQueue.filter(q => q.urgency === 'ROUTINE').length], ['Overloaded facilities', facilities.filter(f => ['orange', 'red'].includes(f.colour)).length], ['Average wait', `${waitingQueue.length ? Math.round(waitingQueue.reduce((sum, q) => sum + q.waitingMinutes, 0) / waitingQueue.length) : 0} min`]].map(([label, value]) => <article key={label}><span>{label}</span><strong>{data ? value : '—'}</strong></article>)}</div><div className="ac-flow"><b>Assessment received</b><span>→</span><b>Urgency & eligibility</b><span>→</span><b>Atomic reservation</b><span>→</span><b>Doctor consultation</b></div><p className="admin-caption">Allocation is automatic. Administrators monitor capacity; they do not assign individual patients. Emergency referrals run in parallel with matching.</p></>}
    {tab === 'queue' && <Table columns={['Patient / urgency', 'Facility', 'Arrival', 'Speciality', 'Position', 'Waiting', 'Planning estimate', 'Assigned doctor', 'Status']} rows={queue.map(q => [<span data-emergency={q.urgency === 'EMERGENCY'} key={q.id}><b>{q.patientId}</b><br /><span className={`ac-priority ${q.urgency.toLowerCase()}`}>{q.urgency}</span></span>, facilityName(q.facilityId), time(q.arrivedAt), q.speciality, q.position ?? '—', `${q.waitingMinutes} min`, q.estimatedWaitMinutes === null ? 'Unavailable' : `~${q.estimatedWaitMinutes} min`, name(assignments.find(a => a.id === q.assignmentId)?.doctorId), words(q.status)])} />}
    {tab === 'doctors' && <Table columns={['Doctor', 'Speciality', 'Facility / region', 'Duty', 'Availability', 'Workload', 'Active reservation', 'Verified update']} rows={doctors.map(d => [<span key={d.id}><b>{d.name}</b><br />{d.registrationNumber}</span>, d.speciality, `${facilityName(d.facilityId)} / ${d.region}`, `${time(d.dutyStart)}–${time(d.dutyEnd)}`, <span key={d.id} className={`ac-priority ${d.status === 'AVAILABLE' ? 'available' : ''}`}>{words(d.status)}</span>, `${d.activeAssignmentId ? 1 : 0} / 1`, d.activeAssignmentId || '—', time(d.lastSeen)])} />}
    {tab === 'caregrid' && <><h3>CAREGRID — demand & availability</h3><Caregrid facilities={facilities.filter(f => (speciality === 'all' || data.doctors.some(d => d.facilityId === f.id && d.speciality === speciality)) && (urgency === 'all' || queue.some(q => q.facilityId === f.id)) && (status === 'all' || doctors.some(d => d.facilityId === f.id)))} selected={selected} onSelect={selectFacility} />{selection && <div className="ac-detail"><h3>{selection.name}</h3><p>{selection.district} · {selection.region} · {selection.capacity} consultation slots · maximum wait {selection.maxWaitMinutes} minutes</p><p>{selection.specialities.map(s => `${s.speciality}: ${s.total}`).join(' · ')}</p><p>{queue.filter(q => q.facilityId === selected).map(q => `${q.patientId} (${q.urgency}, ${words(q.status)})`).join(' · ') || 'No patient arrivals in the selected view.'}</p></div>}</>}
    {tab === 'allocation' && <><Table columns={['Reservation', 'Patient', 'Doctor', 'Priority', 'Status', 'Assigned', 'Response', 'Attempt / failure']} rows={[...assignments].reverse().map(a => [a.id, a.patientId, name(a.doctorId), a.urgency, words(a.status), time(a.assignedAt), a.acknowledgedAt ? `${Math.round((a.acknowledgedAt - a.assignedAt) / 1000)} sec` : 'Awaiting / not acknowledged', `${a.attempt} · ${a.failureReason || '—'}`])} /><h3>Notification outbox</h3><Table columns={['Event', 'Recipient', 'Delivery status', 'Attempts']} rows={(data?.notifications || []).slice(-15).reverse().map(n => [words(n.kind), n.recipient || 'Configured emergency response adapter', `${n.status}${n.lastError ? ` · ${n.lastError}` : ''}`, n.attempts])} /><h3>Audit trail</h3><Table columns={['Time', 'Event', 'Entity', 'Actor']} rows={(data?.audit || []).slice(0, 20).map(e => [time(e.at), words(e.type), e.entityId, e.actor])} /></>}
    {tab === 'forecast' && <><p className="ac-notice">Next-hour planning baseline using up to 7 days of arrivals. {demo ? 'Historical arrivals are synthetic DEMO DATA.' : 'Estimates depend on observed history.'} Rosters are never changed automatically. This is an average-rate baseline, not a validated demand model.</p><Table columns={['Facility / speciality', 'Expected arrivals', 'Projected queue', 'Required doctors', 'Available regionally', 'Shortage', 'Evidence']} rows={(data?.forecasts || []).filter(f => facilityIds.has(f.facilityId) && (speciality === 'all' || f.speciality === speciality)).map(f => [`${facilityName(f.facilityId)} / ${f.speciality}`, f.available ? f.expectedArrivals : 'Insufficient data', f.projectedQueue ?? '—', f.requiredDoctors ?? '—', f.availableDoctors ?? '—', f.shortage ?? '—', f.available ? `${f.basis}; ${f.durationBasis}` : f.reason])} empty="No arrival history available for forecasting." /></>}
    {tab === 'emergency' && <><p className="ac-warning">Emergency response and referral must proceed independently of video or doctor availability. {demo ? 'All events below are simulated.' : 'Pending delivery is not an acknowledged emergency response.'}</p><Table columns={['Emergency / patient', 'Facility', 'Detected', 'Assigned clinician', 'Event status', 'Referral status', 'Hospital acknowledgement', 'Escalation']} rows={emergencies.filter(e => e.status === 'ACTIVE').map(e => [`${e.id} / ${e.patientId}`, facilityName(e.facilityId), time(e.createdAt), name(e.assignedDoctorId), e.status, e.referralStatus, e.hospitalAcknowledgedAt ? `${e.referralDestination} · ${time(e.hospitalAcknowledgedAt)}` : 'Not acknowledged', e.reason])} empty="No active emergency events in this view." /></>}
    {tab === 'consultation' && <><p className="admin-caption">{demo ? 'DEMO doctor interface: select a fictional clinician to simulate their actions.' : 'Only the verified doctor may acknowledge and complete their own assignments.'} <Link href="/doctor/autocare">Open doctor workspace ↗</Link></p>{demo && <label className="ac-doctor-select">Simulated doctor<select value={consultationDoctor || ''} onChange={e => setDoctorId(e.target.value)}>{data?.doctors.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>}{(demo || data?.role === 'doctor') && <div className="ac-doctor-actions"><button disabled={!canAct} onClick={() => command('doctor-status', { doctorId: consultationDoctor, status: 'AVAILABLE' })}>Confirm ready / heartbeat</button><button disabled={!canAct} onClick={() => command('doctor-status', { doctorId: consultationDoctor, status: 'UNAVAILABLE' })}>Unavailable / leave</button></div>}{ownAssignments.map(a => { const row = data.queue.find(q => q.id === a.queueId); return <article className={`ac-case ${a.urgency === 'EMERGENCY' ? 'ac-case-emergency' : ''}`} key={a.id}><span className="ac-priority emergency">{a.urgency}</span><h3>{a.patientId} · {name(a.doctorId)}</h3><p>{row?.summary}</p><p>{row?.speciality} · {words(a.status)} · Arrived {time(row?.arrivedAt)}</p><pre>{JSON.stringify({ findings: row?.assessment?.findings || 'Not supplied', vitals: row?.assessment?.vitals || 'Not supplied', uncertain: row?.assessment?.uncertain }, null, 2)}</pre>{(demo || data?.role === 'doctor') && <div className="ac-doctor-actions">{a.status === 'DOCTOR_NOTIFIED' && <button disabled={!canAct} onClick={() => command('acknowledge', { assignmentId: a.id })}>Acknowledge assignment</button>}{a.status === 'AWAITING_CONSULTATION' && <button disabled={!canAct} onClick={() => command('start', { assignmentId: a.id })}>Start consultation</button>}{a.status !== 'DOCTOR_NOTIFIED' && <button disabled={!canAct} onClick={() => command('video', { assignmentId: a.id })}>Create secure video session</button>}</div>}{a.status === 'IN_CONSULTATION' && (demo || data?.role === 'doctor') && <form className="ac-clinical-form" onSubmit={e => { e.preventDefault(); command('complete', { assignmentId: a.id, clinicalNotes: notes, treatmentPlan: plan }); }}><label>Clinical observations<textarea maxLength={4000} required value={notes} onChange={e => setNotes(e.target.value)} /></label><label>Clinician decision / treatment plan<textarea maxLength={4000} required value={plan} onChange={e => setPlan(e.target.value)} /></label><button disabled={!canAct}>Complete consultation</button></form>}</article>; })}{!ownAssignments.length && <p className="admin-empty">No active assignments for this clinician.</p>}{video && video.expiresAt > Date.now() && <a href={video.url} target="_blank" rel="noreferrer">Join secure consultation ↗</a>}</>}
    {tab === 'queue' && queue.filter(q => q.status === 'SELF_CARE').map(q => <div className="ac-detail" key={q.id}><h3>{q.patientId} · Approved upstream self-care pathway</h3><p>{typeof q.assessment?.approvedGuidance === 'string' ? q.assessment.approvedGuidance : 'No approved guidance supplied. Return to the existing patient workflow for guidance.'}</p></div>)}
    <p className="admin-caption">Assessment integration: POST /api/autocare · Live state: server-sent events · Worker: {data?.workerAt ? time(data.workerAt) : 'not confirmed'} · Revision {data?.revision ?? '—'}</p>
  </section>;
}
