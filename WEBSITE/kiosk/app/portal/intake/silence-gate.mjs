// Only ends a turn after speech followed by a substantial pause. No audio is discarded.
export class SilenceGate {
 constructor({silenceMs=2500,noSpeechMs=12000,maxMs=58000,threshold=.012,minSpeechMs=180}={}){Object.assign(this,{silenceMs,noSpeechMs,maxMs,threshold,minSpeechMs});this.started=null;this.previous=null;this.lastVoice=null;this.voiceMs=0;}
 observe(rms,now){
  if(this.started===null){this.started=now;this.previous=now;}
  const elapsed=Math.min(200,Math.max(0,now-this.previous));this.previous=now;
  if(rms>=this.threshold){this.voiceMs+=elapsed;this.lastVoice=now;}
  if(now-this.started>=this.maxMs)return 'limit';
  if(this.voiceMs>=this.minSpeechMs&&now-this.lastVoice>=this.silenceMs)return 'complete';
  if(this.voiceMs<this.minSpeechMs&&now-this.started>=this.noSpeechMs)return 'no-speech';
  return null;
 }
}
export function speechChunks(text,limit=700){
 const words=String(text).trim().split(/\s+/).filter(Boolean);const chunks=[];let chunk='';
 for(const word of words){if(chunk&&chunk.length+word.length+1>limit){chunks.push(chunk);chunk='';}chunk+=(chunk?' ':'')+word;}
 if(chunk)chunks.push(chunk);return chunks;
}
