const key='medikit-voice-journey';
export function queueVoiceJourney(kind,path){
  sessionStorage.setItem(key,JSON.stringify({kind,path,at:Date.now()}));
  window.dispatchEvent(new Event('medikit-voice-journey'));
}
export function pendingVoiceJourney(){
  try{const value=JSON.parse(sessionStorage.getItem(key));return value&&Date.now()-value.at<120000?value:null;}catch{return null;}
}
export function finishVoiceJourney(){sessionStorage.removeItem(key);}
