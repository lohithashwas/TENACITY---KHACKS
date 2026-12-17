import { browserUtterance } from './browser-speech.mjs';
import { playBundledSpeech, unlockSpeechAudio } from './bundled-speech.mjs';
export { unlockSpeechAudio } from './bundled-speech.mjs';

let current = null;
function focus(active) {
  window.dispatchEvent(new CustomEvent('medikit-voice-focus', { detail: { owner: 'speech-engine', active } }));
}
export function cancelSpokenText() {
  if (current) { const previous = current; current = null; previous.cancel(); }
  window.speechSynthesis?.cancel();
  focus(false);
}
export function speechChunks(text, limit = 180) {
  const words = String(text).trim().split(/\s+/u);
  const chunks = []; let part = '';
  for (const word of words) {
    if (part && part.length + word.length > limit) { chunks.push(part); part = ''; }
    part += (part ? ' ' : '') + word;
  }
  if (part) chunks.push(part);
  return chunks;
}
// One speaker for the entire app. Completion means audio finished, not just queued.
export async function speakText(text, language = 'en') {
  cancelSpokenText();
  if (!String(text).trim()) return true;
  const abort=new AbortController();
  const job = { cancelled: false, cancel() { this.cancelled = true; abort.abort(); this.finish?.(false); } };
  current = job; focus(true);
  try {
    let template;
    try { template = await browserUtterance('', language); } catch { template = null; }
    if (job.cancelled) return false;
    for (const chunk of speechChunks(text)) {
      if (job.cancelled) return false;
      let completed;
      if(!template) {
        completed=await playBundledSpeech(chunk,language,abort.signal);
      } else try { completed = await new Promise((resolve, reject) => {
        const utterance = new window.SpeechSynthesisUtterance(chunk);
        utterance.lang = template.lang; utterance.voice = template.voice;
        utterance.rate = 0.96;
        let settled = false;
        const finish = (ok, error) => {
          if (settled) return; settled = true; clearTimeout(timer);
          job.finish = null; error ? reject(error) : resolve(ok);
        };
        const timer = setTimeout(() => finish(false, new Error('Speech playback timed out')), 35000);
        job.finish = finish;
        utterance.onend = () => finish(true);
        utterance.onerror = event => finish(false, job.cancelled ? null : new Error(event.error || 'Speech playback unavailable'));
        try { window.speechSynthesis.speak(utterance); } catch (error) { finish(false, error); }
      }); } catch(error) {
        if(job.cancelled)return false;
        window.speechSynthesis?.cancel();template=null;
        completed=await playBundledSpeech(chunk,language,abort.signal);
      }
      if (!completed) return false;
    }
    return true;
  } finally {
    if (current === job) { current = null; window.speechSynthesis?.cancel(); focus(false); }
  }
}
