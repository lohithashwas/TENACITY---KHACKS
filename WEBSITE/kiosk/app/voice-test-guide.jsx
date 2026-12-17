'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useI18n } from './i18n';
import { voiceFocus } from './use-background-mic';
import { speakText, cancelSpokenText, unlockSpeechAudio } from './speech-engine.mjs';
import { speechUnavailable } from './browser-speech.mjs';
import { listenOnce } from './recognition-session.mjs';
import { flowCopy, flowCommand, parseVoiceAnswer, questionPrompt, voiceAnswerRetry } from './voice-flow.mjs';
import { voiceText } from './voice-translations.mjs';

export default function VoiceTestGuide({questions,onAnswer,onComplete,initialAnswers={},readyHint=false,owner='guide',title}) {
  const {language}=useI18n(); const copy=flowCopy[language]||flowCopy.en;
  const [active,setActive]=useState(false),[step,setStep]=useState(0),[phase,setPhase]=useState('ready'),[message,setMessage]=useState(''),[transcript,setTranscript]=useState(''),[review,setReview]=useState(null);
  const controller=useRef(null),index=useRef(0),answers=useRef({}),latest=useRef({}),started=useRef(false);
  latest.current={questions,onAnswer,onComplete,initialAnswers};
  const stop=useCallback(()=>{
    controller.current?.abort();controller.current=null;cancelSpokenText();voiceFocus(owner,false);setActive(false);setPhase('ready');
  },[owner]);
  useEffect(()=>{ const halt=()=>stop();window.addEventListener('medikit-stop-guidance',halt);return()=>{window.removeEventListener('medikit-stop-guidance',halt);stop();}; },[stop,language]);
  async function submit(){
    const missing=latest.current.questions.findIndex(q=>(q.required||q.options)&&!String(answers.current[q.key]??'').trim());
    if(missing>=0){index.current=missing;run(missing);return;}
    const values={...answers.current};stop();setMessage(copy.done);setReview(null);latest.current.onComplete(values);
  }
  async function run(from=index.current){
    unlockSpeechAudio().catch(()=>{});
    stop();const abort=new AbortController();controller.current=abort;const signal=abort.signal;
    answers.current={...latest.current.initialAnswers};index.current=from;setStep(from);setActive(true);setTranscript('');setMessage('');voiceFocus(owner,true);
    await new Promise(resolve=>setTimeout(resolve,300));
    let attempts=0;
    try {
      while(!signal.aborted){
        const questions=latest.current.questions;const reviewing=index.current>=questions.length;
        const question=questions[index.current];setStep(index.current);setPhase('speaking');
        const summary=questions.map(q=>`${voiceText(q.label,language)}: ${voiceText(answers.current[q.key]||copy.skipped,language)}`).join('. ');
        const prompt=reviewing?summary+'. '+copy.review:questionPrompt(question,language);
        setReview(reviewing?{...answers.current}:null);setMessage(prompt);
        const spoken=await speakText(prompt,language);
        if(signal.aborted)return;
        if(!spoken){stop();setMessage(copy.paused);return;}
        await new Promise(resolve=>setTimeout(resolve,250));if(signal.aborted)return;
        setPhase('listening');setTranscript('');
        let raw;
        try{raw=await listenOnce({language,signal,onTranscript:setTranscript});}
        catch(error){
          if(signal.aborted)return;
          if(error.message==='no-speech'&&++attempts<3){setMessage(copy.silence);continue;}
          stop();setMessage(error.message==='no-speech'?copy.paused:copy.unavailable);return;
        }
        if(signal.aborted)return;
        const command=flowCommand(raw);
        if(command==='stop'){stop();if(/mic off|stop listening|மைக் அணை|माइक बंद/i.test(raw))window.dispatchEvent(new Event('medikit-mic-disable'));setMessage(copy.paused);return;}
        if(command==='repeat')continue;
        if(command==='back'){index.current=Math.max(0,index.current-1);attempts=0;continue;}
        if(reviewing){if(command==='confirm'){await submit();return;}attempts++;}
        else {
          const value=command==='skip'&&!question.required&&!question.options?'':parseVoiceAnswer(question,raw,language);
          if(value!==null&&(!command||command==='skip')){
            answers.current[question.key]=value;latest.current.onAnswer(question.key,value);
            index.current++;attempts=0;continue;
          }
          attempts++;
        }
        if(attempts>=3){stop();setMessage(copy.paused);return;}
        const retry=reviewing?copy.retry:voiceAnswerRetry(question,raw,language);
        setPhase('speaking');setMessage(retry);await speakText(retry,language);
      }
    }catch(error){if(!signal.aborted){stop();setMessage(speechUnavailable(language));}}
  }
  const runRef=useRef(run);runRef.current=run;
  useEffect(()=>{
    if(!readyHint||started.current)return;
    const timer=setTimeout(()=>{started.current=true;runRef.current(0);},450);return()=>clearTimeout(timer);
  },[readyHint]);
  return <aside className={`voice-test-guide${active?' active':''}`} data-voice-ignore="true">
    <div className="voice-test-copy"><span className="voice-test-icon" aria-hidden="true">◉</span><div><b>{title||copy.title}</b><p>{active?`${Math.min(step+1,questions.length)} / ${questions.length} · ${phase==='listening'?copy.listen:copy.speaking}`:copy.ready}</p></div></div>
    <div className="voice-guide-actions"><button type="button" data-voice-start="true" className={`voice-test-button${active?' stop':''}`} onClick={()=>active?stop():run()}>{active?copy.stop:copy.start}</button>{active&&<><button type="button" onClick={()=>run(index.current)}>{copy.repeat}</button><button type="button" onClick={()=>run(Math.max(0,index.current-1))}>{copy.back}</button></>}</div>
    {message&&<p className="voice-guide-prompt" role="status">{message}</p>}
    {transcript&&<p className="voice-guide-transcript" aria-live="polite">“{transcript}”</p>}
    {review&&<div className="voice-guide-review"><dl>{questions.map(q=><div key={q.key}><dt>{voiceText(q.label,language)}</dt><dd>{voiceText(review[q.key]||copy.skipped,language)}</dd></div>)}</dl><button type="button" className="voice-test-button" onClick={submit}>{copy.confirm}</button></div>}
  </aside>;
}
