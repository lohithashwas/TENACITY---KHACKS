import assert from 'node:assert/strict';import {careIntent,providers} from '../app/care-directory.mjs';
for(const [text,expected] of [['order the prescription','medicine'],['order the percription','medicine'],['buy medicines','medicine'],['book a scan','scan'],['I want an MRI','scan'],['book a blood test','lab'],['home collection','lab'],['nearby care','all'],['do not order medicine',null],['cancel scan',null],['download the report',null]])assert.equal(careIntent(text),expected,text);
for(const p of providers){assert.ok(p.url.startsWith('https://'));assert.ok(p.address);assert.ok(p.phone);assert.ok(p.services.length);}
console.log('PASS care voice commands and researched directory records');
