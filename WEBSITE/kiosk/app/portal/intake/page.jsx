'use client';

import Link from 'next/link';
import {useEffect, useRef, useState} from 'react';
import {PortalShell, RequireRole} from '../../portal-shell';
import {voiceFocus} from '../../use-background-mic';
import {cancelSpokenText} from '../../speech-engine.mjs';
import {createEncounter, encounterCautions, measurementModules, followUpModules, urgentOptions, sources} from './intake-model.mjs';
import './intake.css';
import {conversationCopy} from './conversation-copy.mjs';
import VoiceConversation from './voice-conversation';
import {initialLanguageSelection,recognitionLanguage,speechLanguageDecision} from './language-policy.mjs';

const initial = {language:'auto', detectedLanguage:null, age:'', ageUnit:'years', reporter:'self', consent:false, complaint:'', duration:'', severity:'', associated:'', conditions:'', medicines:'', allergies:'', fever:'unknown', urgent:[], urgentAnswer:'unknown', confirmed:false};
const fields = ['complaint','duration','severity','associated','conditions','medicines','allergies'];
const labels = ['Main health concern','When it started','Severity / effect on daily activities','Other symptoms','Existing conditions','Current medicines','Allergies'];
const translations = {
 en:{title:'Voice intake', intro:'Tell us what is happening, then review your words.', record:'Record answer', read:'Read question', stop:'Stop recording', use:'Use reviewed transcript', confirm:'I reviewed every answer, including medicine names, numbers and words such as “no”.', urgent:'Get urgent medical help now. Do not wait for this form or sensor readings.'},
 ta:{title:'குரல் வழி உடல்நலப் பதிவு', intro:'உங்கள் பிரச்சனையைச் சொல்லி, பதிவான சொற்களைச் சரிபார்க்கவும்.', record:'பதில் பதிவு', read:'கேள்வியைக் கேட்க', stop:'பதிவை நிறுத்து', use:'சரிபார்த்த உரையைப் பயன்படுத்து', confirm:'மருந்துப் பெயர்கள், எண்கள் மற்றும் “இல்லை” போன்ற சொற்கள் உட்பட அனைத்துப் பதில்களையும் சரிபார்த்தேன்.', urgent:'உடனே அவசர மருத்துவ உதவியைப் பெறுங்கள். இந்தப் படிவம் அல்லது சாதன அளவீடுகளுக்காகக் காத்திருக்க வேண்டாம்.'},
 hi:{title:'आवाज़ से स्वास्थ्य जानकारी', intro:'अपनी समस्या बताएँ, फिर लिखे हुए शब्दों की जाँच करें।', record:'जवाब रिकॉर्ड करें', read:'सवाल सुनें', stop:'रिकॉर्डिंग रोकें', use:'जाँचे हुए शब्द इस्तेमाल करें', confirm:'मैंने दवाइयों के नाम, संख्याएँ और “नहीं” जैसे शब्द सहित सभी जवाब जाँच लिए हैं।', urgent:'तुरंत आपातकालीन चिकित्सा सहायता लें। इस फ़ॉर्म या सेंसर रीडिंग का इंतज़ार न करें।'}
};
async function checked(response) {
 if(response.ok)return response;
 const error=await response.json().catch(()=>({}));
 throw new Error(typeof error.detail==='string'?error.detail:error.error||'Speech request failed. You can type your answer.');
}
let recorderScript;
function loadRecorder(){
 if(window.MedikitPCMRecorder)return Promise.resolve();
 if(!recorderScript)recorderScript=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/api/local-assistant/pcm-recorder.js';script.onload=resolve;script.onerror=()=>{script.remove();recorderScript=null;reject(new Error('Start the local speech service, or type your answer.'));};document.head.appendChild(script);});
 return recorderScript;
}

function Intake(){
 const [form,setForm]=useState(initial),[status,setStatus]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[recording,setRecording]=useState(''),[review,setReview]=useState(null),[report,setReport]=useState(null),[audio,setAudio]=useState('');
 const [dialogActive,setDialogActive]=useState(false);
 const control=useRef({sequence:0,recorder:null,timer:null,abort:null,audioURL:null});
 const audioElement=useRef(null);
 const spokenLanguage=form.language==='auto'?form.detectedLanguage||'en':form.language;
 const copy=translations[spokenLanguage]||translations.en, conversation=conversationCopy(spokenLanguage,form.reporter,form.fever), questions=conversation.questions, cautions=encounterCautions(form);
 useEffect(()=>{
  voiceFocus('patient-intake-page',true);cancelSpokenText();window.dispatchEvent(new CustomEvent('medikit-stop-guidance'));
  const active=control.current;
  return()=>{active.sequence++;clearTimeout(active.timer);active.recorder?.cancel();active.abort?.abort();if(active.audioURL)URL.revokeObjectURL(active.audioURL);voiceFocus('patient-intake-page',false);};
 },[]);
 function update(key,value){setForm(previous=>({...previous,[key]:value,...(key==='language'?{detectedLanguage:null}:{}),confirmed:false,voiceConversation:previous.voiceConversation?{...previous.voiceConversation,completed:false,manuallyEdited:true}:undefined}));setReport(null);}
 function receiveConversation(next){setForm(next);setReport(null);if(next.confirmed){try{setReport(createEncounter(next,crypto.randomUUID()));setError('');}catch(e){setError(e.message);}}}
 function cancel(){const active=control.current;active.sequence++;clearTimeout(active.timer);active.recorder?.cancel();active.recorder=null;active.abort?.abort();audioElement.current?.pause();setRecording('');setBusy(false);setStatus('Cancelled. Your typed answers are unchanged.');}
 async function record(key){
  const active=control.current, sequence=++active.sequence;
  active.abort?.abort();active.abort=new AbortController();audioElement.current?.pause();setError('');setBusy(true);setReview(null);setStatus('Allow microphone access to record up to 58 seconds.');
  try{
   await loadRecorder();if(sequence!==active.sequence)return;
   const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}});
   if(sequence!==active.sequence){stream.getTracks().forEach(track=>track.stop());return;}
   const recorder=new window.MedikitPCMRecorder(stream,'/api/local-assistant/pcm-worklet.js');active.recorder=recorder;
   recorder.onerror=()=>{if(sequence===active.sequence){clearTimeout(active.timer);setRecording('');setBusy(false);setError('Recording failed. Please retry or type your answer.');}};
   recorder.onstop=async(blob)=>{
    if(sequence!==active.sequence)return;clearTimeout(active.timer);setRecording('');setStatus('Transcribing locally… Longer recordings can take time.');
    try{
     const response=await checked(await fetch('/api/local-assistant/transcribe?model=turbo&mixed=false&language='+recognitionLanguage(initialLanguageSelection(form)),{method:'POST',headers:{'Content-Type':'audio/wav'},body:blob,signal:active.abort.signal}));
     const data=await response.json();if(sequence!==active.sequence)return;
     if(!data.text?.trim())throw new Error('No speech was found. Retry or type your answer.');
     const decision=speechLanguageDecision(initialLanguageSelection(form),data);
     if(decision.status==='choose')throw new Error('Language could not be identified confidently, or is unsupported. Choose Tamil, Hindi or English and record again.');
     setReview({key,text:data.text,detectedLanguage:decision.selection.code});setStatus('Check the transcript before adding it to your answers.');
    }catch(e){if(sequence===active.sequence)setError(e.message);}finally{if(sequence===active.sequence)setBusy(false);}
   };
   await recorder.start();if(sequence!==active.sequence){recorder.cancel();return;}
   setRecording(key);setStatus('Recording… Finish your answer, then press Stop.');active.timer=setTimeout(()=>recorder.stop(),58000);
  }catch(e){if(sequence===active.sequence){setBusy(false);setError(e.message);}}
 }
 async function read(index){
  const active=control.current,sequence=++active.sequence;active.abort=new AbortController();setBusy(true);setError('');setStatus('Preparing the local female voice…');audioElement.current?.pause();
  try{
   const response=await checked(await fetch('/api/local-assistant/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:typeof index==='number'?questions[index]:conversation[index],voice:spokenLanguage==='ta'?'ta_rasa':spokenLanguage==='hi'?'hi_alpha':'en_heart',speed:1}),signal:active.abort.signal}));
   const blob=await response.blob();if(sequence!==active.sequence)return;
   if(active.audioURL)URL.revokeObjectURL(active.audioURL);active.audioURL=URL.createObjectURL(blob);setAudio(active.audioURL);setStatus('Question audio is ready. Press Play.');
  }catch(e){if(sequence===active.sequence)setError(e.message);}finally{if(sequence===active.sequence)setBusy(false);}
 }
 function prepare(event){event.preventDefault();try{setReport(createEncounter(form,crypto.randomUUID()));setError('');setStatus('Confirmed summary ready. It has not been sent to a clinician.');}catch(e){setError(e.message);}}
 function download(){const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='medikit-intake-'+report.encounterId+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 return <PortalShell title={copy.title} subtitle={copy.intro}><main className="intake" translate="no" data-speech-ignore>
  <section className="intake-banner"><b>MEDIKIT · patient intake prototype</b><p>Your words become a reviewed summary. This page does not diagnose illness or order tests. Questions can be spoken in Tamil, Hindi or English. Additional setup instructions and warning signs below are in English.</p><p>Answers stay in this page until you export them. Speech is sent to the configured local assistant service. Refreshing clears this intake. Use demo information while clinical and security validation is pending.</p></section>
  {cautions.urgent&&<div className="intake-urgent" role="alert"><strong>{copy.urgent}</strong><p>Contact your local emergency service or go to the nearest emergency department. A young baby with reported fever needs urgent professional assessment.</p></div>}
  <VoiceConversation initialForm={form} onProgress={receiveConversation} onActiveChange={setDialogActive} disabled={busy}/>
  <form onSubmit={prepare} data-voice-managed="true">
   <fieldset disabled={dialogActive} className="intake-manual-fields"><legend>Intake details · filled as you talk</legend>
   <section className="intake-card"><h2>1. Let’s get to know you</h2><div className="intake-grid">
    <label>Speech language<select disabled={busy} value={form.language} onChange={e=>{update('language',e.target.value);setReview(null);}}><option value="auto">Auto detect · Tamil / Hindi / English</option><option value="en">English</option><option value="ta">தமிழ் · Tamil</option><option value="hi">हिन्दी · Hindi</option></select></label>
    <label>{conversation.age}<input type="number" min="0" step="1" value={form.age} onChange={e=>update('age',e.target.value)}/></label>
    <label>Age unit<select value={form.ageUnit} onChange={e=>update('ageUnit',e.target.value)}><option value="years">Whole years</option><option value="months">Months (including newborn: 0)</option></select></label>
    <label>Who is reporting?<select value={form.reporter} onChange={e=>update('reporter',e.target.value)}><option value="self">Patient</option><option value="caregiver">Parent / caregiver</option></select></label>
   </div><button type="button" disabled={busy} onClick={()=>read('age')}>{copy.read}: {conversation.age}</button><label className="intake-check"><input type="checkbox" checked={form.consent} onChange={e=>update('consent',e.target.checked)}/>I agree to use this local prototype and, if reporting for someone else, have their or their guardian’s permission. Do not enter names, ID numbers or contact details.</label></section>
   <section className="intake-card"><h2>2. Check for urgent concerns first</h2><p>This short list cannot rule out an emergency. If seriously unwell or unsure, seek urgent professional help.</p>
    {urgentOptions.map(option=><label className="intake-check" key={option.id}><input type="checkbox" checked={form.urgent.includes(option.id)} onChange={e=>update('urgent',e.target.checked?[...form.urgent,option.id]:form.urgent.filter(id=>id!==option.id))}/>{option.text}</label>)}
    <div className="intake-grid"><label>Have you reviewed these warning signs?<select value={form.urgentAnswer} onChange={e=>update('urgentAnswer',e.target.value)}><option value="unknown">Not sure / not yet reviewed</option><option value="reviewed">Reviewed; selections above are correct</option></select></label><label>{conversation.fever}<select value={form.fever} onChange={e=>update('fever',e.target.value)}><option value="unknown">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></label></div><button type="button" disabled={busy} onClick={()=>read('fever')}>{copy.read}: {conversation.fever}</button>
   </section>
   <section className="intake-card"><h2>3. Tell us what is happening</h2><p>Speak one answer at a time, or type. Review medicine names, numbers and negative statements carefully.</p>
    {fields.map((key,index)=><div className="intake-answer" key={key}><label htmlFor={'intake-'+key}>{labels[index]}<span lang={spokenLanguage}>{questions[index]}</span></label><textarea id={'intake-'+key} rows={key==='complaint'?3:2} value={form[key]} onChange={e=>update(key,e.target.value)}/><div className="intake-buttons"><button type="button" disabled={busy||!form.consent} onClick={()=>record(key)}>{copy.record}</button><button type="button" disabled={busy} onClick={()=>read(index)}>{copy.read}</button>{recording===key&&<button type="button" className="intake-stop" onClick={()=>{clearTimeout(control.current.timer);control.current.recorder?.stop();setRecording('');}}>{copy.stop}</button>}</div></div>)}
    <div role="status" aria-live="polite">{status}</div>{busy&&<button type="button" onClick={cancel}>Cancel speech request</button>}{error&&<p role="alert" className="intake-error">{error}</p>}
    {audio&&<audio ref={audioElement} src={audio} controls/>}
    {review&&<aside className="intake-review"><h3>Review transcript · {labels[fields.indexOf(review.key)]}</h3><textarea aria-label="Review transcript" rows={4} value={review.text} onChange={e=>setReview({...review,text:e.target.value})}/><button type="button" disabled={!review.text.trim()} onClick={()=>{setForm(previous=>({...previous,[review.key]:review.text.trim(),detectedLanguage:review.detectedLanguage||previous.detectedLanguage,confirmed:false,voiceConversation:undefined}));setReport(null);setReview(null);}}>{copy.use}</button><button type="button" onClick={()=>setReview(null)}>Discard transcript</button></aside>}
   </section>
   <section className="intake-card"><h2>4. Confirm your summary</h2><label className="intake-check"><input type="checkbox" checked={form.confirmed} onChange={e=>{setForm(previous=>({...previous,confirmed:e.target.checked}));setReport(null);}}/>{copy.confirm}</label><button className="intake-primary" disabled={busy} type="submit">Prepare confirmed summary</button>
    {report&&<div className="intake-review"><h3>Ready for professional review</h3><p>{report.nextStep}</p><p>No sensor readings have been attached. No diagnostic tests have been ordered.</p><button type="button" onClick={download}>Download intake JSON</button><details><summary>View structured summary</summary><pre>{JSON.stringify(report,null,2)}</pre></details></div>}
   </section>
   </fieldset>
  </form>
  <section className="intake-card"><h2>Measurement modules</h2><p>Project inventory only. A healthcare professional must decide which measurements or tests are appropriate, especially for children. MQTT patient/device mapping is pending; none of these modules is connected to this encounter.</p><div className="intake-modules">{measurementModules.map(module=><article key={module.id}><b>{module.title}</b><p>{module.device}</p><small>{module.category} · {module.unit}</small><span>Not connected to this encounter</span></article>)}</div><p>Future modules: {followUpModules.join(', ')}.</p><Link href="/portal/live-device">Open existing device dashboard →</Link></section>
  <details className="intake-card"><summary>Guidance sources and limits</summary><p>This prototype is not a validated triage system. No warning signs selected does not establish that you are safe. Qwen is not used to decide diagnoses, tests or treatment here.</p>{sources.map(source=><p key={source.url}><a href={source.url} target="_blank" rel="noreferrer">{source.name}</a></p>)}</details>
 </main></PortalShell>;
}
export default function Page(){return <RequireRole role="patient"><Intake/></RequireRole>;}
