'use client';

export function DemandChart({ hours, daily = false }) {
  const points = daily ? Object.values(hours.reduce((groups, h) => { const key = new Date(h.at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }); groups[key] ||= { label: key, arrivals: 0, emergencies: 0 }; groups[key].arrivals += h.arrivals; groups[key].emergencies += h.emergencies; return groups; }, {})) : hours.slice(-24).map(h => ({ ...h, label: new Date(h.at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }));
  const maximum = Math.max(4, ...points.map(p => p.arrivals));
  const x = index => 42 + index * 610 / Math.max(points.length - 1, 1);
  const y = value => 200 - value / maximum * 155;
  const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p.arrivals)}`).join(' ');
  return <><svg className="ops-line-chart" viewBox="0 0 680 245" role="img" aria-label={`Patient arrivals and emergency arrivals over the last ${daily ? '7 days' : '24 hours'}`}>
    <defs><linearGradient id="ops-demand-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#248b71" stopOpacity=".22"/><stop offset="100%" stopColor="#248b71" stopOpacity="0"/></linearGradient></defs>
    {[0, 1, 2, 3, 4].map(i => <g key={i}><line x1="42" x2="652" y1={200 - i * 38.75} y2={200 - i * 38.75} stroke="#e9eeed" strokeDasharray="3 5"/><text x="25" y={204 - i * 38.75} textAnchor="end">{Math.round(maximum * i / 4)}</text></g>)}
    {points.length > 0 && <><path d={`${path} L${x(points.length - 1)},200 L42,200 Z`} fill="url(#ops-demand-fill)"/><path d={path} fill="none" stroke="#248b71" strokeWidth="2.5" strokeLinejoin="round"/><polyline points={points.map((p, i) => `${x(i)},${y(p.emergencies)}`).join(' ')} fill="none" stroke="#dc8c6f" strokeWidth="2" strokeDasharray="4 4"/>{points.map((p, i) => <g key={i}><circle cx={x(i)} cy={y(p.arrivals)} r="5" fill="#248b71" stroke="white" strokeWidth="2"><title>{p.label}: {p.arrivals} arrivals, {p.emergencies} emergencies</title></circle>{(daily || i % 4 === 0 || i === points.length - 1) && <text x={x(i)} y="228" textAnchor="middle">{p.label}</text>}</g>)}</>}
  </svg><div className="ops-chart-legend"><span><i/>Patient arrivals</span><span><i className="coral"/>Emergency arrivals</span></div></>;
}

export function CapacityDonut({ doctors }) {
  const available = doctors.filter(d => d.status === 'AVAILABLE').length;
  const occupied = doctors.filter(d => ['BUSY', 'RESERVED'].includes(d.status)).length;
  const other = doctors.length - available - occupied;
  const segments = [{ label: 'Available', value: available, colour: '#23896e' }, { label: 'In consultation / reserved', value: occupied, colour: '#92c4b3' }, { label: 'Off duty / unavailable', value: other, colour: '#e5ebe8' }];
  let offset = 0;
  return <div className="ops-donut-wrap"><div className="ops-donut"><svg viewBox="0 0 180 180" role="img" aria-label={`${available} available, ${occupied} occupied and ${other} unavailable doctors`}><circle cx="90" cy="90" r="69" fill="none" stroke="#eff3f1" strokeWidth="16"/>{segments.map(s => { const length = doctors.length ? s.value / doctors.length * 433.54 : 0; const start = offset; offset += length; return <circle key={s.label} cx="90" cy="90" r="69" fill="none" stroke={s.colour} strokeWidth="16" strokeDasharray={`${length} ${433.54 - length}`} strokeDashoffset={-start} transform="rotate(-90 90 90)"><title>{s.label}: {s.value}</title></circle>; })}</svg><div><strong>{doctors.length}</strong><span>clinicians</span></div></div><div className="ops-donut-legend">{segments.map(s => <div key={s.label}><i style={{ background: s.colour }}/><span>{s.label}</span><b>{s.value}</b></div>)}</div></div>;
}

export function DemandHeatmap({ demand, facilities, selected, onSelect, daily }) {
  const rows = facilities.map(f => {
    const hours = demand.find(d => d.facilityId === f.id)?.hours || [];
    const buckets = daily ? Object.values(hours.reduce((groups, hour) => { const label = new Date(hour.at).toLocaleDateString([], { weekday: 'short', day: 'numeric' }); groups[label] ||= { label, arrivals: 0 }; groups[label].arrivals += hour.arrivals; return groups; }, {})) : hours.slice(-12).map(h => ({ label: new Date(h.at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }), arrivals: h.arrivals }));
    return { ...f, buckets };
  });
  const max = Math.max(1, ...rows.flatMap(r => r.buckets.map(b => b.arrivals)));
  const colours = ['#f0f4f1', '#d8eade', '#a4cfb4', '#62ac8b', '#287e61'];
  return <><div className="ops-heat-scroll"><div className="ops-heatmap" style={{ '--heat-columns': rows[0]?.buckets.length || 12 }}>
    <div className="ops-heat-axis"><span>FACILITY</span>{rows[0]?.buckets.map((b, i) => <span key={i}>{daily ? b.label : b.label.replace(':00', '')}</span>)}</div>
    {rows.map(row => <div className={`ops-heat-row ${selected === row.id ? 'selected' : ''}`} key={row.id}><button onClick={() => onSelect(row.id)} title={`Inspect ${row.name}`}>{row.name}<small>{row.waiting} waiting now</small></button>{row.buckets.map((bucket, i) => <button key={i} aria-label={`${row.name}, ${bucket.label}: ${bucket.arrivals} arrivals`} title={`${row.name} · ${bucket.label} · ${bucket.arrivals} arrivals`} onClick={() => onSelect(row.id)} style={{ background: colours[bucket.arrivals ? Math.max(1, Math.ceil(bucket.arrivals / max * 4)) : 0] }}>{bucket.arrivals > 0 ? bucket.arrivals : ''}</button>)}</div>)}
  </div></div>{!facilities.length && <div className="ops-empty">No facilities match the selected filters.</div>}<div className="ops-heat-footer"><span>{daily ? 'Daily arrivals · last 7 days' : 'Hourly arrivals · last 12 hours'} · local time</span><div><span>Lower</span>{colours.map(colour => <i key={colour} style={{ background: colour }}/ >)}<span>Higher</span></div></div></>;
}

export function ForecastBars({ forecasts, facilities }) {
  const rows = forecasts.filter(f => f.available);
  const max = Math.max(1, ...rows.flatMap(r => [r.requiredDoctors, r.availableDoctors]));
  return <><div className="ops-chart-legend"><span><i/>Available</span><span><i className="pale"/>Required</span></div><div className="ops-forecast-bars">{rows.map((row, i) => <div key={i}><header><span>{facilities.find(f => f.id === row.facilityId)?.name || row.facilityId}</span><b>{row.shortage ? `${row.shortage} short` : 'Covered'}</b></header><div className="ops-bar-track"><span style={{ width: `${row.availableDoctors / max * 100}%` }}/><b>{row.availableDoctors}</b></div><div className="ops-bar-track required"><span style={{ width: `${row.requiredDoctors / max * 100}%` }}/><b>{row.requiredDoctors}</b></div><small>{row.speciality} · next-hour estimate</small></div>)}</div>{!rows.length && <div className="ops-empty">Forecasts appear after sufficient arrival history is available.</div>}</>;
}
