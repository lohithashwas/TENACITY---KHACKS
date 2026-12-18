import test from 'node:test';
import assert from 'node:assert/strict';
import { createEncounter } from '../app/portal/intake/intake-model.mjs';
import { initialLanguageSelection, typedLanguageDecision, speechLanguageDecision } from '../app/portal/intake/language-policy.mjs';
const form = { consent: true, confirmed: true, age: '29', ageUnit: 'years', reporter: 'self', complaint: 'Sample intake concern', language: 'en', urgent: [], urgentAnswer: 'reviewed' };
test('intake requires consent, a valid reporter and review before saving', () => {
  for (const change of [{ consent: false }, { confirmed: false }, { reporter: 'unknown' }, { age: '' }, { complaint: ' ' }]) assert.throws(() => createEncounter({ ...form, ...change }, 'test-encounter'));
});
test('confirmed intake remains patient-reported and does not generate diagnoses or orders', () => {
  const record = createEncounter(form, 'test-encounter', '2026-12-18T00:00:00Z');
  assert.equal(record.confirmation.patientConfirmed, true);
  assert.equal(record.clinicalUseValidated, false);
  assert.equal(record.clinicalInterpretation, null);
  assert.deepEqual(record.diagnosticTestsOrdered, []);
  assert.equal(record.patientContext.ageMonths, 348);
});
test('manual language remains selected and ambiguous speech requires a choice', () => {
  const manual = initialLanguageSelection({ language: 'ta' });
  assert.equal(typedLanguageDecision(manual, 'English words').code, 'ta');
  const automatic = initialLanguageSelection({ language: 'auto' });
  assert.equal(typedLanguageDecision(automatic, 'yes').locked, false);
  assert.equal(speechLanguageDecision(automatic, { language: 'hi', text: 'yes', audio_seconds: 0.4, language_probability: 0.99 }).status, 'choose');
});
