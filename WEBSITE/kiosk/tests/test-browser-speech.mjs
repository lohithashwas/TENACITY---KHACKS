import assert from 'node:assert/strict';
import { browserUtterance } from '../app/browser-speech.mjs';

const events = new EventTarget();
let voices = [{ lang: 'en-US' }];
globalThis.window = {
  speechSynthesis: {
    getVoices: () => voices,
    addEventListener: (...args) => events.addEventListener(...args),
    removeEventListener: (...args) => events.removeEventListener(...args)
  },
  SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } }
};
for (const language of ['ta', 'te']) {
  voices = [{ lang: 'en-US' }];
  const pending = browserUtterance('Localized speech', language);
  setTimeout(() => {
    voices.push({ lang: `${language}-IN` });
    events.dispatchEvent(new Event('voiceschanged'));
  }, 10);
  const utterance = await pending;
  assert.equal(utterance.lang, `${language}-IN`);
  assert.equal(utterance.voice.lang, `${language}-IN`);
}
voices = [{ lang: 'en-US' }];
await assert.rejects(browserUtterance('తెలుగు', 'te'), /Language voice unavailable/);
for (const language of ['ta', 'hi']) {
  voices = [
    { name: 'Remote voice', lang: `${language}-IN`, localService: false },
    { name: 'Installed voice', lang: `${language}-IN`, localService: true }
  ];
  assert.equal((await browserUtterance('Native speech', language)).voice.name, 'Installed voice');
}
console.log('PASS: delayed voices, no incorrect English fallback, installed Tamil/Hindi voices preferred');
