export function speechUnavailable(language) {
  return {
    en: 'Audio could not start. Tap Hear instructions or Start voice assistance, and check that this tab is not muted.',
    ta: 'ஒலி தொடங்கவில்லை. குரல் உதவியைத் தொடங்கு பொத்தானை அழுத்தி, உலாவியின் ஒலி முடக்கப்படவில்லை என்பதைச் சரிபார்க்கவும்.',
    hi: 'आवाज़ शुरू नहीं हुई। वॉइस सहायता शुरू करें दबाएं और देखें कि ब्राउज़र टैब म्यूट नहीं है।',
    te: 'తెలుగు వాయిస్ అందుబాటులో లేదు. పరికరంలో తెలుగు వాయిస్ ఇన్‌స్టాల్ చేయండి. తెరపై బటన్లను ఉపయోగించవచ్చు.'
  }[language] || 'Speech audio is unavailable.';
}

const checkedLanguages=new Set();
export async function browserUtterance(text, language) {
  if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) throw new Error('Speech unavailable');
  const matchesLanguage = voice => voice.lang.toLowerCase().replace('_', '-').split('-')[0] === language;
  let voices = window.speechSynthesis.getVoices();
  if (!voices.some(matchesLanguage) && !checkedLanguages.has(language)) {
    await new Promise(resolve => {
      let timer;
      const done = () => { clearTimeout(timer); window.speechSynthesis.removeEventListener('voiceschanged', done); resolve(); };
      window.speechSynthesis.addEventListener('voiceschanged', done);
      timer = setTimeout(done, 1500);
    });
    voices = window.speechSynthesis.getVoices();
    checkedLanguages.add(language);
  }
  const matching = voices.filter(matchesLanguage);
  if (!matching.length) throw new Error('Language voice unavailable');
  const utterance = new window.SpeechSynthesisUtterance(text);
  utterance.lang = `${language}-IN`;
  const local = matching.filter(voice => voice.localService === true);
  const preferred = local.length ? local : matching;
  utterance.voice = preferred.find(voice => voice.lang.toLowerCase().replace('_', '-') === `${language}-in`) || preferred[0] || null;
  return utterance;
}
