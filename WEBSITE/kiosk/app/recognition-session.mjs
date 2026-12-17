export function listenOnce({language,signal,onTranscript,timeout=18000}) {
  return new Promise((resolve,reject)=>{
    const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!Recognition||!window.isSecureContext){reject(new Error('unavailable'));return;}
    if(signal?.aborted){reject(new DOMException('Cancelled','AbortError'));return;}
    const recognizer=new Recognition();let settled=false;
    recognizer.lang=language+'-IN';recognizer.continuous=false;recognizer.interimResults=true;recognizer.maxAlternatives=1;
    const finish=(value,error)=>{
      if(settled)return;settled=true;clearTimeout(timer);
      signal?.removeEventListener('abort',cancel);
      recognizer.onresult=recognizer.onend=recognizer.onerror=null;
      try{recognizer.abort();}catch{}
      error?reject(error):resolve(value);
    };
    const cancel=()=>finish(null,new DOMException('Cancelled','AbortError'));
    const timer=setTimeout(()=>finish(null,new Error('no-speech')),timeout);
    signal?.addEventListener('abort',cancel,{once:true});
    recognizer.onresult=event=>{
      const results=Array.from(event.results);const text=results.map(r=>r[0].transcript).join(' ');
      onTranscript?.(text);
      if(results.some(r=>r.isFinal))finish(results.filter(r=>r.isFinal).map(r=>r[0].transcript).join(' '));
    };
    recognizer.onerror=event=>finish(null,new Error(event.error));
    recognizer.onend=()=>finish(null,new Error('no-speech'));
    try{recognizer.start();}catch(error){finish(null,error);}
  });
}
