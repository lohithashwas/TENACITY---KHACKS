import test from 'node:test';
import assert from 'node:assert/strict';
import { readAccounts, readSession, roleHome } from '../app/frontend-session.mjs';

let values = {};
globalThis.window = { localStorage: { getItem: key => values[key] ?? null } };

test('missing, corrupt and unsupported sessions do not open a workspace', () => {
  for (const value of [undefined, 'invalid json', 'null', '{}', '{"name":"Test","email":"test@example.test","role":"owner"}']) {
    values = { 'medikit-session': value }; assert.equal(readSession(), null);
  }
});
test('recognised preview roles resolve to their own workspace', () => {
  for (const [role, destination] of [['patient', '/portal'], ['doctor', '/doctor'], ['admin', '/admin']]) {
    values = { 'medikit-session': JSON.stringify({ name: 'Preview user', email: 'preview@example.test', role }) };
    assert.equal(readSession().role, role); assert.equal(roleHome(role), destination);
  }
});
test('malformed or unavailable local account storage leaves the preview usable', () => {
  for (const value of ['invalid json', '{}', 'null', '[null,{},42]']) { values = { 'medikit-users': value }; assert.deepEqual(readAccounts(), []); }
  const previous = window.localStorage;
  window.localStorage = { getItem() { throw new Error('Storage unavailable'); } };
  assert.equal(readSession(), null); assert.deepEqual(readAccounts(), []);
  window.localStorage = previous;
});
test('registration records support patient and clinician previews, not administrator registration', () => {
  const account = { name: 'Preview user', email: 'preview@example.test', password: 'example-only' };
  values = { 'medikit-users': JSON.stringify([{ ...account, role: 'patient' }, { ...account, role: 'doctor' }, { ...account, role: 'admin' }]) };
  assert.deepEqual(readAccounts().map(record => record.role), ['patient', 'doctor']);
});
