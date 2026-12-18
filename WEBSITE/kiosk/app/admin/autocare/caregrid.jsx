'use client';
import { useEffect, useRef, useState } from 'react';
import 'leaflet/dist/leaflet.css';

export default function Caregrid({ facilities, selected, onSelect, compact = false }) {
  const element = useRef(null); const mapRef = useRef(null); const layers = useRef(null); const leaflet = useRef(null);
  const [ready, setReady] = useState(false); const [mapError, setMapError] = useState('');
  const locations = facilities.filter(f => f.coordinatesVerified && Number.isFinite(f.latitude) && Number.isFinite(f.longitude));
  const coordinatesKey = locations.map(f => `${f.id}:${f.latitude}:${f.longitude}`).join('|');
  useEffect(() => {
    if (!locations.length || !element.current) return;
    let disposed = false;
    import('leaflet').then(module => {
      if (disposed) return;
      const L = module.default || module; leaflet.current = L;
      const map = L.map(element.current, { scrollWheelZoom: false, zoomControl: false, attributionControl: true });
      mapRef.current = map;
      L.control.zoom({ position: 'bottomright' }).addTo(map);
      const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }).addTo(map);
      tiles.on('tileerror', () => { if (!disposed) setMapError('Some basemap tiles could not load. Campus markers and capacity remain available.'); });
      layers.current = L.layerGroup().addTo(map);
      map.fitBounds(locations.map(f => [f.latitude, f.longitude]), { padding: [55, 55], maxZoom: 16 });
      map.whenReady(() => { if (!disposed) { map.invalidateSize(); setReady(true); } });
    }).catch(() => { if (!disposed) setMapError('Map could not load. Use the facility list below.'); });
    return () => { disposed = true; setReady(false); mapRef.current?.remove(); mapRef.current = null; layers.current = null; };
  }, [coordinatesKey]);
  useEffect(() => {
    if (!ready || !layers.current) return;
    const L = leaflet.current; const group = layers.current; group.clearLayers();
    const colours = { green: '#258b70', yellow: '#d5b04b', orange: '#e09b4a', red: '#d26b62' };
    if (locations.length > 1) L.polyline(locations.map(f => [f.latitude, f.longitude]), { color: '#438b79', weight: 2, opacity: 0.5, dashArray: '5 9', interactive: false }).addTo(group);
    for (const facility of locations) {
      const colour = colours[facility.colour] || colours.green;
      const demand = facility.waiting + facility.emergencies * 3;
      const radius = 90 + Math.min(demand, 25) * 10;
      for (let ring = 3; ring >= 1; ring--) L.circle([facility.latitude, facility.longitude], { radius: radius * ring / 1.5, color: colour, fillColor: colour, fillOpacity: ring === 1 ? 0.16 : 0.055, weight: 0, interactive: false }).addTo(group);
      const badge = document.createElement('div'); badge.className = `campus-map-pin ${facility.id === selected ? 'selected' : ''}`; badge.style.setProperty('--pin-colour', colour);
      const count = document.createElement('strong'); count.textContent = String(facility.patients); badge.append(count);
      const label = document.createElement('span'); label.textContent = facility.name === 'Anna University Central' ? 'Central Campus' : facility.name;
      if (facility.id.endsWith('-A')) { label.style.left = '27px'; label.style.top = '-9px'; label.style.transform = 'none'; }
      if (facility.id.endsWith('-B')) { label.style.left = '-9px'; label.style.top = '24px'; label.style.transform = 'translateX(-100%)'; }
      badge.append(label);
      const details = document.createElement('div'); details.className = 'campus-map-tooltip';
      const title = document.createElement('strong'); title.textContent = facility.name; details.append(title);
      for (const line of [`${facility.district}, ${facility.region}`, `${facility.waiting} waiting · ${facility.emergencies} emergencies`, `${facility.available} available · ${facility.busy} occupied`, `${facility.utilisation ?? 0}% capacity utilisation`]) { const row = document.createElement('span'); row.textContent = line; details.append(row); }
      L.marker([facility.latitude, facility.longitude], { icon: L.divIcon({ html: badge, className: 'campus-map-icon', iconSize: [38, 38], iconAnchor: [19, 19] }), title: `${facility.name}: ${facility.patients} active patients`, keyboard: true }).addTo(group).bindTooltip(details, { direction: 'top', offset: [0, -21] }).on('click', () => onSelect(facility.id));
    }
  }, [ready, JSON.stringify(locations), selected, onSelect]);
  return <div className={`campus-caregrid ${compact ? 'compact' : ''}`}>
    <div className="campus-map-frame"><div className="ac-map campus-map" ref={element} hidden={!locations.length} aria-label="Anna University campus healthcare demand map"/>{!!locations.length && <><div className="campus-map-location"><span>CAREGRID / CHENNAI</span><strong>Anna University</strong><small>Guindy · Tamil Nadu</small></div><div className="campus-map-legend"><i/>Manageable<i className="orange"/>High demand<i className="red"/>Priority pressure</div></>}{!locations.length && <div className="ops-empty">Verified geographic coordinates are required to display the demand map.</div>}</div>
    {mapError && <p className="ops-footnote" role="status">{mapError}</p>}
    {!compact && <div className="ac-facility-grid">{facilities.map(f => <button key={f.id} onClick={() => onSelect(f.id)} aria-pressed={selected === f.id} className={`ac-facility ac-${f.colour}`}><span>{f.district} · {f.region}</span><strong>{f.name}</strong><b>{f.waiting} waiting / {f.available} available</b><span>{f.emergencies} emergencies · {f.busy} occupied · {f.utilisation ?? '—'}% capacity</span></button>)}</div>}
  </div>;
}
