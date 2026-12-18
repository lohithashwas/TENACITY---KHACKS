export const supportedLanguages=['en','ta','hi'];
export const languageNames={en:'English',ta:'தமிழ் · Tamil',hi:'हिन्दी · Hindi'};
export function initialLanguageSelection(form){
 const auto=form.language==='auto';
 const detected=auto&&supportedLanguages.includes(form.detectedLanguage)?form.detectedLanguage:null;
 const code=auto?detected:supportedLanguages.includes(form.language)?form.language:'en';
 return {mode:auto?'auto':'manual',code:code||null,locked:!auto||Boolean(detected),source:auto?(detected?'previous-answer':null):'manual',probability:null};
}
export function recognitionLanguage(selection){return selection.mode==='auto'&&!selection.locked?'auto':selection.code||'en';}
function letters(text){return String(text).replace(/[^\p{L}\p{M}]/gu,'');}
function shortReply(text){return /^(?:yes|no|yeah|yep|nope|ok|okay|sure|none|repeat|back|stop|pause|ஆம்|ஆமாம்|ஆமா|இல்லை|இல்ல|சரி|हाँ|हां|नहीं|नही|जी हाँ|जी नहीं)[.!?।\s]*$/i.test(String(text).trim())||letters(text).length<5;}
export function typedLanguage(text){
 if(shortReply(text))return null;
 if(/[\u0b80-\u0bff]/.test(text))return 'ta';
 if(/[\u0900-\u097f]/.test(text))return 'hi';
 // Script inference is only a convenience for typed testing, not acoustic detection.
 if(!/[^\p{Script=Latin}\p{N}\p{P}\p{Z}\s]/u.test(text)&&String(text).trim().split(/\s+/).length>=3&&letters(text).length>=10)return 'en';
 return null;
}
export function speechLanguageDecision(selection,result){
 if(selection.mode==='manual'||selection.locked)return {status:'keep',selection};
 const code=result.language,probability=result.language_probability;
 if(!supportedLanguages.includes(code))return {status:'choose',reason:'unsupported',candidate:code||null,selection};
 if(shortReply(result.text||'')||!(result.audio_seconds>=1))return {status:'choose',reason:'too-short',candidate:code,selection};
 if(typeof probability!=='number'||!Number.isFinite(probability)||probability<.65)return {status:'choose',reason:'uncertain',candidate:code,selection};
 const script=typedLanguage(result.text||'');
 if((script==='ta'||script==='hi')&&script!==code)return {status:'choose',reason:'script-mismatch',candidate:code,selection};
 return {status:'detected',selection:{mode:'auto',code,locked:true,source:'whisper',probability}};
}
export function typedLanguageDecision(selection,text){
 if(selection.mode==='manual'||selection.locked)return selection;
 const code=typedLanguage(text);
 return code?{mode:'auto',code,locked:true,source:'typed-script',probability:null}:selection;
}
