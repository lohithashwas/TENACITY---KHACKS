'use client';
import {useEffect,useState} from 'react';
import {createPortal} from 'react-dom';
import {usePathname} from 'next/navigation';
import {useI18n} from './i18n';
import VoiceTestGuide from './voice-test-guide';
import {visible} from './voice-page-actions.mjs';
import {flowCopy} from './voice-flow.mjs';

function fieldsFor(form){
  return [...form.querySelectorAll('input,select,textarea')].filter(el=>visible(el)&&!el.disabled&&!el.readOnly&&!['current-password','new-password'].includes(el.autocomplete)&&!['password','hidden','file','submit','button','checkbox','radio'].includes(el.type));
}
function fieldLabel(field){
  const label=field.labels?.[0]?.cloneNode(true);
  label?.querySelectorAll('input,select,textarea,[data-voice-ignore]').forEach(el=>el.remove());
  return field.getAttribute('aria-label')||label?.textContent.trim()||field.placeholder||field.name||field.type;
}
function applyValue(field,value){
  const proto=field.tagName==='SELECT'?HTMLSelectElement.prototype:field.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
  const actual=field.tagName==='SELECT'?[...field.options].find(o=>o.textContent===value)?.value??value:value;
  Object.getOwnPropertyDescriptor(proto,'value').set.call(field,actual);
  field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));
  field.focus({preventScroll:true});
}
function FormGuide({form}){
  const {language}=useI18n();const copy=flowCopy[language]||flowCopy.en;
  const fields=fieldsFor(form);const [answers,setAnswers]=useState({}),[error,setError]=useState('');
  const questions=fields.map((field,index)=>({key:String(index),label:fieldLabel(field),type:field.type,required:field.required,min:field.min||undefined,max:field.max||undefined,options:field.tagName==='SELECT'?[...field.options].filter(o=>!o.disabled&&o.value).map(o=>o.textContent):undefined}));
  if(!fields.length)return null;
  return <div data-voice-ignore="true" className="voice-form-host"><VoiceTestGuide questions={questions} initialAnswers={answers} owner="form-guide" onAnswer={(key,value)=>{applyValue(fields[Number(key)],value);setAnswers(old=>({...old,[key]:value}));}} onComplete={()=>{
    if(!form.reportValidity()){setError(copy.failed);return;}
    form.dataset.voiceSubmitted='true';form.requestSubmit();
  }}/>{form.querySelector('input[type=password],input[type=file]')&&<p className="voice-guide-note">{copy.manual}</p>}{error&&<p role="alert">{error}</p>}</div>;
}
export default function VoiceFormGuide(){
  const pathname=usePathname();const [targets,setTargets]=useState([]);
  useEffect(()=>{
    let hosts=new Map();
    const scan=()=>{
      const forms=[...document.querySelectorAll('form')].filter(form=>visible(form)&&!form.hasAttribute('data-voice-managed')&&fieldsFor(form).length);
      let changed=false;
      for(const [form,host] of hosts){if(!forms.includes(form)){host.remove();hosts.delete(form);changed=true;}}
      for(const form of forms){if(!hosts.has(form)){const host=document.createElement('div');host.dataset.voiceIgnore='true';form.before(host);hosts.set(form,host);changed=true;}}
      if(changed)setTargets([...hosts.entries()]);
    };
    scan();const observer=new MutationObserver(scan);observer.observe(document.body,{childList:true,subtree:true});
    return()=>{observer.disconnect();hosts.forEach(host=>host.remove());};
  },[pathname]);
  return targets.filter(([form,host])=>form.isConnected&&host.isConnected).map(([form,host],index)=>createPortal(<FormGuide form={form}/>,host,String(index)));
}
