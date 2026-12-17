import { flowCopy } from './voice-flow.mjs';
import { cancelSpokenText } from './speech-engine.mjs';

export function visible(element){return !!element?.getClientRects().length&&!element.closest('[hidden],[aria-hidden="true"]');}
export function readPageText(){
  const root=document.querySelector('[role="dialog"]')||document.querySelector('.portal-content')||document.querySelector('main');
  if(!root)return '';
  const clone=root.cloneNode(true);
  clone.querySelectorAll('script,style,input,textarea,[data-speech-ignore],[data-voice-ignore],.voice-assistant').forEach(el=>el.remove());
  return clone.textContent.replace(/\s+/g,' ').trim();
}
export function runPageCommand(raw,language,say){
  const text=raw.toLowerCase().trim();const copy=flowCopy[language]||flowCopy.en;
  const is=phrases=>phrases.includes(text.replace(/[.!?।]$/u,''));
  if(is(['fill this form','fill form','start voice guide','start voice check','answer questions','படிவத்தை நிரப்பு','குரல் பரிசோதனை தொடங்கு','यह फॉर्म भरें','वॉइस गाइड शुरू करें'])){
    const root=document.querySelector('[role="dialog"]')||document;
    const button=[...root.querySelectorAll('[data-voice-start]')].find(visible);
    if(button&&!button.closest('.active'))button.click();else if(!button)say(copy.noFields,language);
    return true;
  }
  if(is(['read','read page','read this page','read this section','read results','படி','வாசி','இந்தப் பகுதியைப் படி','பக்கத்தைப் படி','பக்கத்தை படி','படிக்கவும்','பढ़ो','पढ़ें','इस भाग को पढ़ें','पेज पढ़ो'])){
    const content=readPageText();if(content)say(content,language);return true;
  }
  if(is(['stop reading','quiet','படிப்பதை நிறுத்து','पढ़ना बंद'])){cancelSpokenText();return true;}
  if(is(['scroll down','கீழே','नीचे'])){window.scrollBy({top:window.innerHeight*.65,behavior:'smooth'});return true;}
  if(is(['scroll up','மேலே','ऊपर'])){window.scrollBy({top:-window.innerHeight*.65,behavior:'smooth'});return true;}
  if(is(['close','close dialog','மூடு','बंद करो'])){document.querySelector('[role="dialog"] .close-modal')?.click();return true;}
  if(is(['next field','அடுத்தது','अगला'])){
    const fields=[...document.querySelectorAll('input:not([type=password]),select,textarea')].filter(visible);
    const next=fields[(fields.indexOf(document.activeElement)+1)%fields.length];next?.focus();return true;
  }
  const click=text.match(/^(?:click|press|கிளிக்|அழுத்து|क्लिक|दबाओ)\s+(.+)$/u);
  if(click){
    const root=document.querySelector('[role="dialog"]')||document;
    const matches=[...root.querySelectorAll('button,a[href]')].filter(el=>visible(el)&&!el.disabled&&!el.closest('.voice-assistant')&&[el.getAttribute('aria-label'),el.textContent].some(label=>label?.trim().toLowerCase()===click[1]));
    if(matches.length===1)matches[0].click();
    else say(({en:'Please say the exact name of one visible button.',ta:'திரையில் உள்ள ஒரு பொத்தானின் சரியான பெயரைச் சொல்லவும்.',hi:'स्क्रीन पर दिख रहे एक बटन का सही नाम बोलें।'})[language]||'Please say the exact button name.',language);
    return true;
  }
  const dictation=raw.match(/^(?:type|enter|எழுது|உள்ளிடு|लिखो|लिखें)\s+(.+)$/iu);
  if(dictation){
    const field=document.activeElement;
    if(field?.matches('input:not([type=password]):not([type=file]):not([type=hidden]),textarea')&&!field.disabled&&!field.readOnly&&field.autocomplete!=='current-password'&&field.autocomplete!=='new-password'){
      const proto=field.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto,'value').set.call(field,dictation[1]);field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));
    }
    return true;
  }
  return false;
}
