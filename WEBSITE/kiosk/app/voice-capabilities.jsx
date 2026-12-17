'use client';
import {useEffect,useState} from 'react';
import {speechUnavailable} from './browser-speech.mjs';
export default function VoiceCapabilities({language}){
  const [available,setAvailable]=useState(null);
  useEffect(()=>{
    const synth=window.speechSynthesis;
    const update=()=>setAvailable(Boolean(synth?.getVoices().some(v=>v.lang.toLowerCase().split(/[-_]/)[0]===language)));
    update();synth?.addEventListener('voiceschanged',update);
    return()=>synth?.removeEventListener('voiceschanged',update);
  },[language]);
  const copy={en:'Browser speech · No speech API key required. Internet is usually required for listening. Audio may be processed by your browser provider.',ta:'உலாவி குரல் · குரல் API விசை தேவையில்லை. கேட்பதற்கு பொதுவாக இணையம் தேவை. உலாவி வழங்குநர் ஒலியைச் செயலாக்கலாம்.',hi:'ब्राउज़र वॉइस · स्पीच API कुंजी नहीं चाहिए। सुनने के लिए आम तौर पर इंटरनेट चाहिए। ब्राउज़र प्रदाता ऑडियो प्रोसेस कर सकता है।'};
  const bundled={en:'A bundled voice will be used when no matching device voice is available. The first voice download is about 25 MB.',ta:'சாதன குரல் இல்லாவிட்டால் இணைக்கப்பட்ட தமிழ் குரல் பயன்படுத்தப்படும். முதல் பதிவிறக்கம் சுமார் 25 MB.',hi:'डिवाइस की आवाज़ न मिलने पर शामिल हिंदी आवाज़ चलेगी। पहली बार लगभग 25 MB डाउनलोड होगा।'};
  return <div className="voice-capabilities" role="status"><p>{copy[language]||copy.en}</p>{available===false&&<p>{bundled[language]||bundled.en}</p>}</div>;
}
