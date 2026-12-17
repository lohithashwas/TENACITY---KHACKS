let worker=null,sequence=0,context=null;
const pending=new Map();
export function unlockSpeechAudio(){
  const AudioContext=window.AudioContext||window.webkitAudioContext;
  if(!AudioContext)return Promise.reject(new Error('Audio playback is unavailable'));
  context??=new AudioContext();
  return context.state==='running'?Promise.resolve():context.resume();
}
function synthesize(text,language,signal){
  if(!worker){
    worker=new Worker('/speech/worker.mjs',{type:'module'});
    worker.onmessage=event=>{
      const job=pending.get(event.data.id);if(!job)return;
      event.data.error?job.finish(null,new Error(event.data.error)):job.finish(event.data);
    };
    worker.onerror=()=>{for(const job of pending.values())job.finish(null,new Error('Could not load bundled voices. Reload the page and try again.'));worker?.terminate();worker=null;};
  }
  return new Promise((resolve,reject)=>{
    if(signal.aborted){resolve(null);return;}
    const id=++sequence;
    const finish=(data,error)=>{clearTimeout(timer);signal.removeEventListener('abort',abort);pending.delete(id);error?reject(error):resolve(data);};
    const abort=()=>finish(null);
    const timer=setTimeout(()=>finish(null,new Error('Voice download timed out. Check your connection and retry.')),45000);
    pending.set(id,{finish});signal.addEventListener('abort',abort,{once:true});worker.postMessage({id,text,language});
  });
}
export async function playBundledSpeech(text,language,signal){
  if(!context||context.state!=='running')throw new Error('Tap Start voice assistance or Hear instructions to enable audio.');
  const audio=await synthesize(text,language,signal);if(!audio||signal.aborted)return false;
  const buffer=context.createBuffer(1,audio.pcm.length,audio.sampleRate);buffer.copyToChannel(audio.pcm,0);
  const source=context.createBufferSource();source.buffer=buffer;source.connect(context.destination);
  return new Promise((resolve,reject)=>{
    let settled=false;
    const finish=ok=>{if(settled)return;settled=true;clearTimeout(timer);signal.removeEventListener('abort',abort);source.disconnect();resolve(ok);};
    const abort=()=>{try{source.stop();}catch{}finish(false);};
    const timer=setTimeout(()=>{abort();},(buffer.duration+3)*1000);
    source.onended=()=>finish(!signal.aborted);signal.addEventListener('abort',abort,{once:true});
    try{source.start();}catch(error){clearTimeout(timer);signal.removeEventListener('abort',abort);source.disconnect();reject(error);}
  });
}
