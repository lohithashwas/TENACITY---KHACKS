'use client';

import {useEffect,useRef,useState} from 'react';
import {answerDialog,correctDialog,startDialog,setDialogLanguage,terminalStages,conversationNotes} from './dialog-engine.mjs';
import {SilenceGate,speechChunks} from './silence-gate.mjs';
import {initialLanguageSelection,recognitionLanguage,speechLanguageDecision,typedLanguageDecision,languageNames} from './language-policy.mjs';

let scriptPromise;
async function loadPCM(){
 if(window.MedikitPCMRecorder)return;
 if(!scriptPromise)scriptPromise=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/api/local-assistant/pcm-recorder.js';script.onload=()=>{if(window.MedikitPCMRecorder)resolve();else{scriptPromise=null;script.remove();reject(new Error('Recorder could not load. Use typed answers or restart the speech service.'));}};script.onerror=()=>{scriptPromise=null;script.remove();reject(new Error('Start the local speech service or use typed answers.'));};document.head.appendChild(script);});
 return scriptPromise;
}
async function requireOK(response){if(response.ok)return response;const body=await response.json().catch(()=>({}));throw new Error(typeof body.detail==='string'?body.detail:body.error||'Speech service unavailable. You can continue by typing.');}
function playFinished(audio,signal){return new Promise((resolve,reject)=>{
 const cleanup=()=>{audio.removeEventListener('ended',ended);audio.removeEventListener('error',failed);signal.removeEventListener('abort',aborted);};
 const ended=()=>{cleanup();resolve();},failed=()=>{cleanup();reject(new Error('Audio could not play. Press Repeat question, or continue by typing.'));},aborted=()=>{cleanup();audio.pause();reject(new DOMException('Cancelled','AbortError'));};
 audio.addEventListener('ended',ended);audio.addEventListener('error',failed);signal.addEventListener('abort',aborted,{once:true});
 audio.play().catch(error=>{cleanup();reject(new Error(error.name==='NotAllowedError'?'Your browser paused automatic audio. Press Repeat question to allow playback.':error.message));});
});}
const ui={
 en:{title:'Talk to Medi',intro:'Have a conversation, one question at a time. You can speak, type, pause or correct an answer.',start:'Start conversation',pause:'Pause',resume:'Resume conversation',repeat:'Repeat question',listen:'Speak your answer',finish:'Finish answer',send:'Send answer',end:'End conversation',yes:'Yes',no:'No',unknown:'Not sure',change:'Change an answer',export:'Download conversation notes',placeholder:'Type your answer, or speak when the microphone is listening…',read:'Speak questions aloud',auto:'Listen automatically after each question',silence:'Finish after a 2.5 second pause',consent:'First select your language, who you are answering for, and the consent checkbox below.',limit:'This recording reached the time limit. Review these words before continuing; you can add the rest.',accept:'Use this complete answer',more:'Add more by speaking',draft:'Review recorded answer',correction:'Correct a saved answer',apply:'Ask this again'},
 ta:{title:'மீடியுடன் பேசுங்கள்',intro:'ஒவ்வொரு கேள்விக்கும் பதில் சொல்லுங்கள். பேசலாம், தட்டச்சலாம், இடைநிறுத்தலாம் அல்லது திருத்தலாம்.',start:'உரையாடலைத் தொடங்கு',pause:'இடைநிறுத்து',resume:'தொடரு',repeat:'கேள்வியை மீண்டும் சொல்',listen:'பதிலைப் பேசுங்கள்',finish:'பதிலை முடி',send:'பதிலை அனுப்பு',end:'உரையாடலை முடி',yes:'ஆம்',no:'இல்லை',unknown:'தெரியவில்லை',change:'பதிலை மாற்று',export:'உரையாடல் பதிவைப் பதிவிறக்கு',placeholder:'உங்கள் பதிலை எழுதுங்கள் அல்லது மைக் கேட்கும்போது பேசுங்கள்…',read:'கேள்விகளைச் சத்தமாகச் சொல்',auto:'ஒவ்வொரு கேள்விக்குப் பிறகும் தானாகக் கேள்',silence:'2.5 வினாடி இடைவெளிக்குப் பிறகு பதிவை முடி',consent:'கீழே மொழி, யாருக்காகப் பதிலளிக்கிறீர்கள் மற்றும் ஒப்புதல் பெட்டியை முதலில் தேர்வு செய்யுங்கள்.',limit:'பதிவின் நேர வரம்பை அடைந்தது. தொடர்வதற்கு முன் உரையைச் சரிபார்க்கவும். மீதியையும் சேர்க்கலாம்.',accept:'முழுப் பதிலைப் பயன்படுத்து',more:'மேலும் பேசிச் சேர்',draft:'பதிவான பதிலைச் சரிபார்',correction:'சேமித்த பதிலைத் திருத்து',apply:'மீண்டும் கேள்'},
 hi:{title:'मेडी से बात करें',intro:'एक बार में एक सवाल। आप बोल सकते हैं, लिख सकते हैं, रुक सकते हैं या जवाब सुधार सकते हैं।',start:'बातचीत शुरू करें',pause:'रोकें',resume:'जारी रखें',repeat:'सवाल दोहराएँ',listen:'अपना जवाब बोलें',finish:'जवाब पूरा हुआ',send:'जवाब भेजें',end:'बातचीत समाप्त करें',yes:'हाँ',no:'नहीं',unknown:'पता नहीं',change:'जवाब बदलें',export:'बातचीत डाउनलोड करें',placeholder:'जवाब लिखें या माइक सुन रहा हो तब बोलें…',read:'सवाल बोलकर सुनाएँ',auto:'हर सवाल के बाद अपने आप सुनें',silence:'2.5 सेकंड रुकने पर रिकॉर्डिंग पूरी करें',consent:'पहले नीचे भाषा, किसके लिए जवाब दे रहे हैं और सहमति चुनें।',limit:'रिकॉर्डिंग समय सीमा पर पहुँची। आगे बढ़ने से पहले शब्द जाँचें; बाकी जवाब जोड़ सकते हैं।',accept:'पूरा जवाब इस्तेमाल करें',more:'और बोलकर जोड़ें',draft:'रिकॉर्ड किया जवाब जाँचें',correction:'पुराना जवाब सुधारें',apply:'यह फिर पूछें'},
};
const phases={idle:'Ready to start',preparing:'Preparing local voice…',speaking:'Medi is speaking · microphone is off',listening:'Listening… Speak naturally; pauses under 2.5 seconds stay in the same answer.',transcribing:'Transcribing locally…',ready:'Your turn',paused:'Paused · microphone is off',done:'Confirmed summary ready',urgent:'Urgent medical help recommended',needsReview:'Professional advice needed · warning signs remain uncertain'};

export default function VoiceConversation({initialForm,onProgress,onActiveChange,disabled=false}){
 const [dialog,setDialog]=useState(null),[phase,setPhase]=useState('idle'),[error,setError]=useState(''),[typed,setTyped]=useState(''),[draft,setDraft]=useState(null),[level,setLevel]=useState(0),[audioReady,setAudioReady]=useState(false),[audioEnabled,setAudioEnabled]=useState(true),[autoListen,setAutoListen]=useState(true),[autoFinish,setAutoFinish]=useState(true),[model,setModel]=useState('turbo'),[correction,setCorrection]=useState('complaint');
 const latest=useRef({});latest.current={initialForm,onProgress,onActiveChange,audioEnabled,autoListen,autoFinish,model};
 const [languageNotice,setLanguageNotice]=useState('');
 const active=useRef({sequence:0,disposed:false,abort:null,recorder:null,stream:null,interval:null,timer:null,url:null,dialog:null,pendingAppend:'',limit:false});
 const audioRef=useRef(null);
 const selection=dialog?.languageSelection||initialLanguageSelection(initialForm);
 const interfaceLanguage=dialog?.language||selection.code||'en';
 const c=ui[interfaceLanguage]||ui.en;
 function cancelMedia(){const a=active.current;a.sequence++;a.abort?.abort();clearInterval(a.interval);clearTimeout(a.timer);a.recorder?.cancel();a.recorder=null;a.stream?.getTracks().forEach(track=>track.stop());a.stream=null;audioRef.current?.pause();if(a.url){URL.revokeObjectURL(a.url);a.url=null;}return a.sequence;}
 useEffect(()=>{active.current.disposed=false;return()=>{active.current.disposed=true;cancelMedia();};},[]);
 // A manual edit starts a fresh interaction instead of restoring stale spoken answers.
 useEffect(()=>{if(active.current.dialog&&initialForm!==active.current.dialog.form){cancelMedia();active.current.dialog=null;setDialog(null);setDraft(null);setError('');setLanguageNotice('');setPhase('idle');latest.current.onActiveChange(false);}},[initialForm]);
 function current(sequence){return !active.current.disposed&&sequence===active.current.sequence;}
 function publish(next){active.current.dialog=next;setDialog(next);latest.current.onProgress(next.form);}
 function pause(){cancelMedia();setLevel(0);setPhase('paused');}
 function end(){pause();latest.current.onActiveChange(false);}
 async function deliver(next){
  const sequence=cancelMedia(),a=active.current;publish(next);setError('');setDraft(null);setTyped('');setLevel(0);setAudioReady(false);latest.current.onActiveChange(!terminalStages.has(next.stage));
  if(next.paused){setPhase('paused');return;}
  a.abort=new AbortController();
  try{
   if(latest.current.audioEnabled){
    for(const chunk of speechChunks(next.prompt)){
     if(!current(sequence))return;setPhase('preparing');
     const response=await requireOK(await fetch('/api/local-assistant/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:chunk,voice:next.language==='ta'?'ta_rasa':next.language==='hi'?'hi_alpha':'en_heart',speed:1}),signal:a.abort.signal}));
     const blob=await response.blob();if(!current(sequence))return;
     if(a.url)URL.revokeObjectURL(a.url);a.url=URL.createObjectURL(blob);audioRef.current.src=a.url;setAudioReady(true);setPhase('speaking');await playFinished(audioRef.current,a.abort.signal);
    }
   }
   if(!current(sequence))return;
   if(terminalStages.has(next.stage)){setPhase(next.stage);return;}
   if(latest.current.autoListen)await listen(sequence);else setPhase('ready');
  }catch(e){if(current(sequence)){setError(e.message);setPhase(terminalStages.has(next.stage)?next.stage:'paused');}}
 }
 async function listen(existingSequence,append=''){
  const sequence=existingSequence??cancelMedia(),a=active.current;
  if(!a.dialog||terminalStages.has(a.dialog.stage))return;
  a.abort=new AbortController();a.pendingAppend=append;a.limit=false;setError('');setDraft(null);
  try{
   await loadPCM();if(!current(sequence))return;
   if(!navigator.mediaDevices?.getUserMedia)throw new Error('Microphone access needs HTTPS or localhost. You can type your answer.');
   const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}});
   if(!current(sequence)){stream.getTracks().forEach(track=>track.stop());return;}
   a.stream=stream;
   const recorder=new window.MedikitPCMRecorder(stream,'/api/local-assistant/pcm-worklet.js');a.recorder=recorder;
   recorder.onerror=()=>{if(current(sequence)){clearInterval(a.interval);clearTimeout(a.timer);setPhase('paused');setError('Recording failed. No answer was saved. Please try again or type.');}};
   recorder.onstop=async(blob)=>{
    clearInterval(a.interval);clearTimeout(a.timer);if(!current(sequence))return;setPhase('transcribing');setLevel(0);
    try{
     const response=await requireOK(await fetch('/api/local-assistant/transcribe?model='+latest.current.model+'&language='+recognitionLanguage(a.dialog.languageSelection)+'&mixed=false',{method:'POST',headers:{'Content-Type':'audio/wav'},body:blob,signal:a.abort.signal}));
     const result=await response.json();if(!current(sequence))return;
     if(!result.text?.trim())throw new Error('I did not catch any speech. No answer was saved. Please try again or type.');
     const text=[a.pendingAppend,result.text.trim()].filter(Boolean).join(' ');
     const decision=speechLanguageDecision(a.dialog.languageSelection,result);
     if(decision.status==='choose'){
      setLanguageNotice(decision.reason==='unsupported'?'The detected language is not supported by this conversation. Choose Tamil, Hindi or English, then review these words.':'I could not identify the language confidently. Choose Tamil, Hindi or English, or speak a longer sentence.');
      setDraft({text,limited:a.limit,needsLanguageChoice:true});setPhase('paused');return;
     }
     if(decision.status==='detected')publish(setDialogLanguage(a.dialog,decision.selection));
     setLanguageNotice('');
     if(a.limit||a.pendingAppend){setDraft({text,limited:a.limit});setPhase('ready');}
     else send(text);
    }catch(e){if(current(sequence)){setPhase('paused');setError(e.message);if(a.pendingAppend)setDraft({text:a.pendingAppend,limited:false});}}
   };
   await recorder.start();if(!current(sequence)){recorder.cancel();return;}
   setPhase('listening');
   const analyser=recorder.context.createAnalyser();analyser.fftSize=1024;recorder.source.connect(analyser);const samples=new Float32Array(analyser.fftSize),gate=new SilenceGate();
   a.interval=setInterval(()=>{
    if(!current(sequence))return;
    analyser.getFloatTimeDomainData(samples);const rms=Math.sqrt(samples.reduce((total,value)=>total+value*value,0)/samples.length);setLevel(Math.min(1,rms*8));
    const decision=gate.observe(rms,performance.now());
    if(decision==='no-speech'){cancelMedia();setPhase('paused');setLevel(0);setError('I did not hear an answer. The microphone is off. Press Speak your answer or type to continue.');if(append)setDraft({text:append,limited:false});}
    else if(decision==='limit'||decision==='complete'&&latest.current.autoFinish){a.limit=decision==='limit';clearInterval(a.interval);clearTimeout(a.timer);recorder.stop();}
   },80);
   a.timer=setTimeout(()=>{if(current(sequence)&&recorder.state==='recording'){a.limit=true;clearInterval(a.interval);recorder.stop();}},58000);
  }catch(e){if(current(sequence)){cancelMedia();setLevel(0);setPhase('paused');setError(e.message);}}
 }
 function send(text){
  if(!active.current.dialog||!String(text).trim())return;
  if(String(text).length>2000){setError('Please keep each answer under 2,000 characters. You can correct or add details before confirming.');return;}
  const base=active.current.dialog;
  const languageSelection=typedLanguageDecision(base.languageSelection,text);
  const localized=languageSelection===base.languageSelection?base:setDialogLanguage(base,languageSelection);
  const next=answerDialog(localized,text);setLanguageNotice('');deliver(next);
 }
 function chooseLanguage(language){
  const previous=active.current.dialog;
  if(!previous){latest.current.onProgress({...initialForm,language,detectedLanguage:null,confirmed:false});return;}
  const selected=initialLanguageSelection({language,detectedLanguage:null});
  const next=setDialogLanguage(previous,selected);setLanguageNotice('');
  if(draft){cancelMedia();publish(next);setDraft({...draft,needsLanguageChoice:language==='auto'});setPhase('ready');setError('');}
  else deliver(next);
 }
 function start(){if(!initialForm.consent)return;latest.current.onActiveChange(true);deliver(startDialog(initialForm));}
 function newConversation(){cancelMedia();active.current.dialog=null;setDialog(null);setDraft(null);setError('');setLanguageNotice('');setAudioReady(false);setPhase('idle');latest.current.onActiveChange(false);const fresh=startDialog({language:initialForm.language,reporter:initialForm.reporter,consent:initialForm.consent,age:'',ageUnit:'years',urgent:[]});latest.current.onProgress({...fresh.form,voiceConversation:undefined});}
 function exportNotes(){const report=conversationNotes(active.current.dialog);const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='medikit-conversation-'+Date.now()+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 const running=['preparing','speaking','listening','transcribing'].includes(phase),finished=dialog&&terminalStages.has(dialog.stage);
 return <section className="intake-card voice-dialog" aria-label="Guided voice conversation" lang={interfaceLanguage}>
  <div className="dialog-heading"><div><span className="dialog-kicker">MEDIKIT VOICE</span><h2>{c.title}</h2><p>{c.intro}</p></div><span className={'dialog-phase '+(phase==='listening'?'is-listening':'')}>{phases[phase]}</span></div>
  <div className="dialog-language"><label>Conversation language<select aria-label="Conversation language" value={selection.mode==='auto'?'auto':selection.code} onChange={e=>chooseLanguage(e.target.value)}><option value="auto">Auto detect · தமிழ் / हिन्दी / English</option>{Object.entries(languageNames).map(([code,name])=><option value={code} key={code}>{name}</option>)}</select></label><p role="status">{selection.mode==='auto'?(selection.locked?`${selection.source==='typed-script'?'Text language':'Detected'}: ${languageNames[selection.code]} · kept for short replies`:'Speak your first full answer in Tamil, Hindi or English. The opening greeting is in English; follow-ups use your detected language.'):`Using ${languageNames[selection.code]}`}</p></div>
  {languageNotice&&<p role="alert" className="intake-error">{languageNotice}</p>}
  {!dialog&&<><div className="dialog-settings"><label><input type="checkbox" checked={audioEnabled} onChange={e=>setAudioEnabled(e.target.checked)}/>{c.read}</label><label><input type="checkbox" checked={autoListen} onChange={e=>setAutoListen(e.target.checked)}/>{c.auto}</label><label><input type="checkbox" checked={autoFinish} onChange={e=>setAutoFinish(e.target.checked)}/>{c.silence}</label><label>Speech recognition<select value={model} onChange={e=>setModel(e.target.value)}><option value="turbo">Accuracy · Whisper Turbo</option><option value="base">Faster CPU · Whisper Base (may miss words)</option></select></label></div><p>Speak after each question finishes. Say “repeat”, “back”, “pause” or “change”. Tamil and Hindi commands are supported too. Voice recording stops at 58 seconds; you can add more before accepting a long answer.</p><button type="button" className="intake-primary" disabled={!initialForm.consent||disabled} onClick={start}>{c.start}</button>{!initialForm.consent&&<p>{c.consent}</p>}</>}
  {dialog&&<>
   <details className="dialog-history"><summary>Conversation so far · {dialog.turns.length/2} answers</summary><div>{dialog.turns.map((turn,index)=><p className={turn.role} key={index}><b>{turn.role==='assistant'?'Medi':'You'}: </b>{turn.text}</p>)}</div></details>
   <div className={'dialog-question '+(dialog.stage==='urgent'||dialog.stage==='needsReview'?'dialog-warning':'')} role={dialog.stage==='urgent'?'alert':'status'} aria-live="polite"><b>Medi</b><p>{dialog.prompt}</p></div>
   <audio ref={audioRef} className="dialog-audio" aria-label="Medi question audio" controls style={{display:audioReady?'block':'none'}}/>
   {phase==='listening'&&<div className="dialog-meter" aria-label="Microphone input level"><span style={{width:Math.max(2,level*100)+'%'}}/></div>}
   {error&&<p className="intake-error" role="alert">{error}</p>}
   {draft&&<div className="intake-review"><h3>{c.draft}</h3>{draft.limited&&<p>{c.limit}</p>}<textarea aria-label="Complete recorded answer" value={draft.text} rows={4} onChange={e=>setDraft({...draft,text:e.target.value})}/><button type="button" disabled={running||!draft.text.trim()||draft.needsLanguageChoice} onClick={()=>send(draft.text)}>{c.accept}</button><button type="button" disabled={running} onClick={()=>listen(undefined,draft.needsLanguageChoice?'':draft.text)}>{c.more}</button></div>}
   <div className="dialog-controls">
    {running?<button type="button" onClick={pause}>{c.pause}</button>:!finished&&<button type="button" onClick={()=>deliver({...active.current.dialog,paused:false})}>{phase==='paused'?c.resume:c.repeat}</button>}
    {phase==='listening'&&<button type="button" className="intake-stop" onClick={()=>{clearInterval(active.current.interval);clearTimeout(active.current.timer);active.current.recorder?.stop();}}>{c.finish}</button>}
    {!running&&!finished&&<button type="button" onClick={()=>listen()}>{c.listen}</button>}
    {!finished&&<button type="button" onClick={end}>{c.end}</button>}
    <button type="button" onClick={exportNotes}>{c.export}</button>
   </div>
   {!finished&&<>
    <form onSubmit={e=>{e.preventDefault();send(typed);}} data-voice-managed="true"><label htmlFor="dialog-answer">Your answer<textarea id="dialog-answer" placeholder={c.placeholder} value={typed} onChange={e=>setTyped(e.target.value)} rows={2}/></label><button type="submit" disabled={!typed.trim()}>{c.send}</button></form>
    <div className="dialog-quick"><button type="button" onClick={()=>send(c.yes)}>{c.yes}</button><button type="button" onClick={()=>send(c.no)}>{c.no}</button><button type="button" onClick={()=>send(c.unknown)}>{c.unknown}</button><button type="button" onClick={()=>send('change')}>{c.change}</button><button type="button" onClick={()=>send('back')}>Back one answer</button></div>
   </>}
   <details><summary>{c.correction}</summary><label>Answer to correct<select aria-label="Answer to correct" value={correction} onChange={e=>setCorrection(e.target.value)}>{[['complaint','Symptoms'],['age','Age'],['fever','Fever'],['feverOnset','Fever onset'],['painLocation','Pain location'],['painOnset','Pain onset'],['severity','Effect of pain'],['temperature','Reported temperature'],['digestive','Vomiting / bowel symptoms'],['hydration','Drinking / urine'],['pregnancy','Pregnancy possibility'],['duration','Symptoms onset'],['associated','Other symptoms'],['conditions','Conditions'],['medicines','Medicines'],['allergies','Allergies'],['generalWarning','General warning signs'],['childWarning','Child warning signs'],['painWarning','Severe pain'],['bleedingWarning','Bleeding / urine warning signs']].map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label><button type="button" onClick={()=>deliver(correctDialog(active.current.dialog,correction))}>{c.apply}</button></details>
   <button type="button" onClick={newConversation}>New conversation</button>
  </>}
  {!dialog&&<audio ref={audioRef} className="dialog-audio" controls aria-label="Medi question audio" style={{display:'none'}}/>}
  <p className="dialog-footnote">Guided intake, not a diagnosis or a complete emergency screen. Sensor readings remain disconnected. No tests or treatment are ordered.</p>
 </section>;
}
