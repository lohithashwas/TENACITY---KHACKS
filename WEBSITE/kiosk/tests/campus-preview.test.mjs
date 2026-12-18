import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isCampusPreview, loadCampusPreview } from '../app/admin/autocare/preview.mjs';
const data = JSON.parse(fs.readFileSync(new URL('../public/data/campus-operations.json', import.meta.url)));

test('sample data is explicitly read-only and cannot impersonate a live worker', () => {
  assert.equal(isCampusPreview(data), true);
  assert.equal(isCampusPreview({ ...data, mode: 'live' }), false);
  assert.equal(isCampusPreview({ ...data, workerHealthy: true }), false);
  assert.equal(isCampusPreview({ ...data, queue: null }), false);
});
test('sample cases reference existing campus points and unique clinician reservations', () => {
  const facilityIds = new Set(data.facilities.map(f => f.id));
  const doctorIds = new Set(data.doctors.map(d => d.id));
  assert.ok(data.queue.length > 0); assert.ok(data.doctors.length > 0);
  for (const row of data.queue) { assert.ok(facilityIds.has(row.facilityId)); assert.ok(row.patientId.startsWith('demo-')); }
  const active = data.assignments.filter(a => ['DOCTOR_NOTIFIED', 'AWAITING_CONSULTATION', 'IN_CONSULTATION'].includes(a.status));
  assert.equal(new Set(active.map(a => a.doctorId)).size, active.length);
  assert.ok(active.every(a => doctorIds.has(a.doctorId)));
});
test('preview loading validates response status and payload', async () => {
  global.fetch = async () => Response.json(data); assert.equal((await loadCampusPreview()).preview, true);
  global.fetch = async () => Response.json({ mode: 'live' }); await assert.rejects(loadCampusPreview(), /Invalid/);
  global.fetch = async () => new Response('', { status: 404 }); await assert.rejects(loadCampusPreview(), /unavailable/);
});
