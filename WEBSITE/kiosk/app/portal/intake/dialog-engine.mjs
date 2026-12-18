import {ageInMonths} from './intake-model.mjs';
import {dialogLanguage} from './dialog-language.mjs';
import {initialLanguageSelection,typedLanguageDecision} from './language-policy.mjs';

export const DIALOG_VERSION='medikit-guided-dialog/1';
export const terminalStages=new Set(['done','urgent','needsReview']);
const warningKeys=['generalWarning','childWarning','painWarning','bleedingWarning'];
const yesWords=['yes','yeah','yep','correct','right','that is correct','that’s correct','thats correct','yes correct','yes that is correct','yes thats correct','yes thats right','yes that’s right','yes please','ஆம்','ஆமாம்','ஆமா','சரி','ஆமாம் சரி','உண்டு','हाँ','हां','जी हाँ','जी हां','सही','बिल्कुल'];
const noWords=['no','nope','no thanks','none','not at all','no i am not','no i’m not','இல்லை','இல்ல','கிடையாது','नहीं','नही','जी नहीं'];
const unknownWords=['unknown','not sure','i am not sure','i’m not sure','i dont know','i don’t know','dont know','don’t know','skip','not known','தெரியவில்லை','தெரியல','पता नहीं','मालूम नहीं'];
export function normalized(text){return String(text).normalize('NFKC').toLowerCase().replace(/[.!?,;:।“”"']/g,'').replace(/’/g,'’').replace(/\s+/g,' ').trim();}
export function yesNo(text){const n=normalized(text);if(yesWords.includes(n))return 'yes';if(noWords.includes(n))return 'no';if(unknownWords.includes(n))return 'unknown';return null;}
export function command(text){
 const n=normalized(text);
 if(['repeat','repeat please','say that again','மீண்டும்','திரும்ப சொல்லுங்கள்','दोहराएँ','दोहराएं','फिर से बोलें'].includes(n))return 'repeat';
 if(['pause','stop','stop listening','நிறுத்து','நிறுத்துங்கள்','रुको','रुकिए','बंद करो'].includes(n))return 'pause';
 if(['back','go back','previous','பின்னால்','முந்தையது','पीछे','पिछला'].includes(n))return 'back';
 if(['start over','restart','முதலில் இருந்து','फिर से शुरू'].includes(n))return 'restart';
 if(['change','correct answer','change answer','correction','மாற்று','திருத்து','बदलें','सुधार'].includes(n))return 'change';
 return null;
}
const clauses=text=>String(text).toLowerCase().split(/[.!?;,\n]|\b(?:but|and|with)\b|ஆனால்|மற்றும்|लेकिन|और/).filter(Boolean);
const negated=text=>/\b(?:no|not|without|never|don’t|dont|doesn’t|doesnt|denies|didn’t|didnt)\b|இல்லை|இல்ல\s|கிடையாது|नहीं|नही/.test(text);
const unsure=text=>/\b(?:maybe|perhaps|might|unsure|not sure|if|previously|last year|used to)\b|இருக்கலாம்|தெரியவில்லை|शायद|पता नहीं/.test(text);
const feverPattern=/\bfever(?:ish)?\b|high temperature|காய்ச்சல்|बुखार/;
const abdominalPattern=/\b(?:stomach|tummy|belly|abdominal)(?:\s+\w+){0,2}\s*(?:pain|ache|hurts?)\b|\bstomachache\b|வயிற்று\s*வலி|வயிறு\s*வலி|வயிற்றுவலி|पेट(?:\s+में)?\s*दर्द/;
function mention(text,pattern){
 const found=clauses(text).filter(part=>pattern.test(part));
 if(!found.length)return 'unmentioned';
 const values=found.map(part=>unsure(part)?'unknown':negated(part)?'no':'yes');
 return new Set(values).size===1?values[0]:'unknown';
}
export function symptomMentions(text){return {fever:mention(text,feverPattern),abdominal:mention(text,abdominalPattern)};}
export function explicitWarning(text){
 return clauses(text).some(part=>!negated(part)&&!unsure(part)&&(
  /(?:can(?:not|’t|'t|t)|unable to|struggling to) breathe|severe chest pain|vomit(?:ing)? blood|blood in (?:my |the )?vomit|green vomit|black (?:sticky )?stools?|severe (?:stomach|tummy|belly|abdominal) pain|(?:stomach|tummy|belly|abdominal) pain.{0,20}(?:severe|unbearable)|கடுமையான\s*(?:வயிற்று|நெஞ்சு)\s*வலி|இரத்த\s*வாந்தி|साँस लेने में (?:बहुत )?(?:तकलीफ|तकलीफ़|दिक्कत)|खून की उल्टी|पेट में (?:बहुत )?ते[ज़ज] दर्द/.test(part)
 ));
}
const smallNumbers={zero:0,one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10,eleven:11,twelve:12,thirteen:13,fourteen:14,fifteen:15,sixteen:16,seventeen:17,eighteen:18,nineteen:19,twenty:20,thirty:30,forty:40,fifty:50,sixty:60,seventy:70,eighty:80,ninety:90,'ஒன்று':1,'ஒரு':1,'இரண்டு':2,'மூன்று':3,'நான்கு':4,'ஐந்து':5,'ஆறு':6,'ஏழு':7,'எட்டு':8,'ஒன்பது':9,'பத்து':10,'एक':1,'दो':2,'तीन':3,'चार':4,'पाँच':5,'पांच':5,'छह':6,'सात':7,'आठ':8,'नौ':9,'दस':10,'पच्चीस':25};
export function parseAge(text){
 let n=normalized(text).replace(/[०-९]/g,c=>String(c.charCodeAt(0)-0x966)).replace(/[௦-௯]/g,c=>String(c.charCodeAt(0)-0xbe6));
 if(/\d+[.,]\d+|\bhalf\b|அரை|आधा/.test(String(text)))return null;
 if(/(?:years?|வயது|சால்|साल|वर्ष)/.test(n)&&/(?:months?|மாத|महीन)/.test(n))return null;
 const unit=/months?|மாத|महीन/.test(n)?'months':'years';
 const digits=n.match(/\d+/g);
 let age;
 if(digits){if(digits.length!==1)return null;age=Number(digits[0]);}
 else {
  n=n.replace(/^(?:i am|im|i’m|my age is|he is|she is|they are|நான்|அவருக்கு|எனக்கு|मेरी उम्र|मैं|वह)\s*/,'').replace(/\b(?:years?|old|months?)\b|வயது|மாதங்கள்|மாதம்|சால்|साल|वर्ष|महीने|महीना|हूँ|है|की|का/g,' ').replace(/-/g,' ').trim();
  const words=n.split(/\s+/);
  if(words.length===1&&smallNumbers[n]!==undefined)age=smallNumbers[n];
  else if(words.length===2&&smallNumbers[words[0]]>=20&&smallNumbers[words[1]]>0&&smallNumbers[words[1]]<10)age=smallNumbers[words[0]]+smallNumbers[words[1]];
 }
 return age!==undefined&&ageInMonths(age,unit)!==null?{age:String(age),ageUnit:unit}:null;
}
function explicitAge(text){const match=String(text).match(/(?:\b(?:i am|i’m|im|he is|she is)\s+)?\d+\s*(?:years? old|months? old|வயது|மாத(?:ம்|ங்கள்)|साल|महीने)/i);return match?parseAge(match[0]):null;}
function initialOnsets(text){
 const result={};
 for(const part of clauses(text)){
  const onset=part.match(/\b(?:since\s+(?:yesterday|this morning|last night|today)|for\s+(?:\d+|one|two|three|four|five|six|seven)\s+(?:hours?|days?|weeks?))\b|நேற்று\s*முதல்|\S+\s*நாட்களாக|कल से|\S+\s*दिन से/);
  if(onset&&!negated(part)){if(feverPattern.test(part))result.feverOnset=onset[0];if(abdominalPattern.test(part))result.painOnset=onset[0];}
 }
 return result;
}
function refreshForm(s){
 if(s.languageSelection){s.form.language=s.languageSelection.mode==='auto'?'auto':s.language;s.form.detectedLanguage=s.languageSelection.locked?s.language:null;}
 const aliases={complaint:'complaint',duration:'duration',severity:'severity',associated:'associated',conditions:'conditions',medicines:'medicines',allergies:'allergies'};
 for(const [key,target] of Object.entries(aliases))s.form[target]=s.answers[key]||'';
 s.form.fever=['yes','no'].includes(s.symptoms.fever)?s.symptoms.fever:'unknown';
 s.form.urgentAnswer=warningKeys.filter(key=>s.requiredWarnings.includes(key)).every(key=>s.answers[key]==='no')?'reviewed':'unknown';
 s.form.confirmed=s.stage==='done';
 s.form.voiceConversation={version:DIALOG_VERSION,completed:s.stage==='done',outcome:s.stage,languageSelection:s.languageSelection||null,symptoms:{...s.symptoms},answers:{...s.answers},warningChecks:s.requiredWarnings.map(key=>({question:key,answer:s.answers[key]||'not-answered'})),reportedTemperatureVerified:false,clinicalUseValidated:false};
 return s;
}
export function summaryLines(s){
 const c=dialogLanguage(s.language),labels=c.summaryLabels;
 const lines=[`${labels.complaint}: ${s.answers.complaint||c.unknown}.`,`${labels.age}: ${s.form.age} ${c[s.form.ageUnit]||s.form.ageUnit}.`,`${labels.fever}: ${c[s.form.fever]||c.unknown}.`];
 for(const key of ['feverOnset','painLocation','painOnset','severity','temperature','digestive','hydration','pregnancy','duration','associated','conditions','medicines','allergies'])if(s.answers[key])lines.push(`${labels[key]}: ${s.answers[key]==='unknown'?c.unknown:s.answers[key]}.`);
 return lines;
}
function finish(s,stage,prompt){s.stage=stage;s.prompt=prompt;return refreshForm(s);}
function plan(s){
 const c=dialogLanguage(s.language),a=s.answers;
 if(!a.complaint)return finish(s,'complaint',(s.form.reporter==='caregiver'?c.caregiver+' ':'')+c.complaint);
 if(!s.complaintConfirmed)return finish(s,'confirmComplaint',`${c.heard} ${a.complaint.replace(/[.!?।]+$/,'')}. ${c.confirm}`);
 if(ageInMonths(s.form.age,s.form.ageUnit)===null)return finish(s,'age',s.form.reporter==='caregiver'?c.ageCaregiver:c.age);
 if(!s.ageConfirmed)return finish(s,'confirmAge',`${c.heard} ${s.form.age} ${c[s.form.ageUnit]}. ${c.confirm}`);
 if(ageInMonths(s.form.age,s.form.ageUnit)<3&&s.symptoms.fever==='yes')return finish(s,'urgent',c.infant);
 s.requiredWarnings=['generalWarning',...(ageInMonths(s.form.age,s.form.ageUnit)<216?['childWarning']:[]),...(s.symptoms.abdominal==='yes'?['painWarning','bleedingWarning']:[])];
 for(const key of s.requiredWarnings)if(!a[key])return finish(s,key,c[key]);
 if(s.symptoms.abdominal==='unknown'&&!a.abdominal)return finish(s,'abdominal',c.abdominal);
 if(['unknown','unmentioned'].includes(s.symptoms.fever)&&!a.fever)return finish(s,'fever',c.fever);
 const slots=[...(s.symptoms.fever==='yes'?['feverOnset']:[]),...(s.symptoms.abdominal==='yes'?['painLocation','painOnset','severity']:[]),...(s.symptoms.fever==='yes'?['temperature']:[]),...(s.symptoms.abdominal==='yes'?['digestive','hydration']:[]),...(s.symptoms.abdominal==='yes'&&ageInMonths(s.form.age,s.form.ageUnit)>=144?['pregnancy']:[]),...(s.symptoms.fever!=='yes'&&s.symptoms.abdominal!=='yes'?['duration']:[]),'associated','conditions','medicines','allergies'];
 for(const key of slots)if(!a[key])return finish(s,key,c[key]);
 return finish(s,'confirmSummary',`${c.confirmSummary} ${summaryLines(refreshForm(s)).join(' ')} ${c.summaryQuestion}`);
}
export function startDialog(form){
 const languageSelection=typedLanguageDecision(initialLanguageSelection(form),form.complaint||'');
 const s={version:DIALOG_VERSION,language:languageSelection.code||'en',languageSelection,form:{...form,confirmed:false,urgent:[...(form.urgent||[])]},stage:'complaint',answers:{},symptoms:{fever:'unmentioned',abdominal:'unmentioned'},complaintConfirmed:false,ageConfirmed:ageInMonths(form.age,form.ageUnit)!==null,requiredWarnings:['generalWarning'],history:[],turns:[],paused:false};
 // Typed context is reused, but its words still get a spoken confirmation.
 if(form.complaint?.trim()){s.answers.complaint=form.complaint.trim();s.symptoms=symptomMentions(form.complaint);Object.assign(s.answers,initialOnsets(form.complaint));}
 if(s.form.urgent.length||explicitWarning(form.complaint||'')){s.form.urgent.push('reported-emergency');return finish(s,'urgent',dialogLanguage(s.language).urgent);}
 return plan(s);
}
export function setDialogLanguage(state,selection){
 const s=structuredClone(state);s.languageSelection={...selection};s.language=selection.code||s.language||'en';
 const c=dialogLanguage(s.language);
 if(['confirmComplaint','confirmAge','confirmSummary','complaint'].includes(s.stage))return plan(s);
 if(s.stage==='urgent')return finish(s,s.stage,ageInMonths(s.form.age,s.form.ageUnit)<3&&s.symptoms.fever==='yes'?c.infant:c.urgent);
 if(s.stage==='needsReview')return finish(s,s.stage,s.answers.pregnancy&&yesNo(s.answers.pregnancy)==='yes'?c.pregnancyHelp:c.uncertain);
 return finish(s,s.stage,s.stage==='done'?c.done:c[s.stage]||s.prompt);
}
function snapshot(s){const {history,turns,...rest}=s;return structuredClone(rest);}
export function correctDialog(state,key){
 const s=structuredClone(state);s.paused=false;s.form.confirmed=false;
 if(key==='age'){s.form.age='';s.ageConfirmed=false;delete s.answers.childWarning;}
 else if(key==='complaint'){
  s.answers={};s.symptoms={fever:'unmentioned',abdominal:'unmentioned'};s.complaintConfirmed=false;s.form.urgent=[];
 }else if(key==='fever'){s.symptoms.fever='unknown';delete s.answers.fever;delete s.answers.feverOnset;delete s.answers.temperature;}
 else if(warningKeys.includes(key))delete s.answers[key];
 else delete s.answers[key];
 s.history.push(snapshot(state));return plan(s);
}
export function answerDialog(state,text){
 const raw=String(text).trim();if(!raw||raw.length>2000)return {...state,prompt:dialogLanguage(state.language).clarification+' '+state.prompt};
 const s=structuredClone(state),c=dialogLanguage(s.language),action=command(raw);
 if(action==='repeat')return {...s,paused:false};
 if(action==='pause')return {...s,paused:true};
 if(action==='restart')return startDialog({...s.form,age:'',complaint:''});
 if(action==='back'){
  const previous=s.history.pop();if(!previous)return s;
  return setDialogLanguage({...previous,history:s.history,turns:s.turns,paused:false},s.languageSelection||initialLanguageSelection(s.form));
 }
 if(terminalStages.has(s.stage))return s;
 if(action==='change')return finish(s,'correction',c.correction);
 if(s.stage==='correction'){
  const n=normalized(raw),targets={age:/age|வயது|उम्र/,complaint:/symptom|concern|problem|பிரச்சனை|அறிகுறி|लक्षण|परेशानी/,fever:/fever|காய்ச்சல்|बुखार/,painLocation:/location|வலி இடம்|जगह/,medicines:/medicine|மருந்து|दवा/,allergies:/allerg|ஒவ்வாமை|एलर्जी/};
  const key=Object.keys(targets).find(key=>targets[key].test(n));return key?correctDialog(s,key):finish(s,'correction',c.correction);
 }
 s.history.push(snapshot(state));s.turns.push({role:'assistant',step:s.stage,text:s.prompt},{role:'user',step:s.stage,text:raw});s.paused=false;
 if(explicitWarning(raw)){
  s.answers.reportedWarning=raw;s.form.urgent=[...new Set([...s.form.urgent,'reported-emergency'])];return finish(s,'urgent',c.urgent);
 }
 const value=yesNo(raw),stage=s.stage;
 if(stage==='complaint'){
  if(value==='unknown')return finish(s,'complaint',c.complaint);
  s.answers.complaint=raw;s.symptoms=symptomMentions(raw);Object.assign(s.answers,initialOnsets(raw));
  const age=explicitAge(raw);if(age){Object.assign(s.form,age);s.ageConfirmed=false;}
 }else if(stage==='confirmComplaint'){
  if(value==='yes')s.complaintConfirmed=true;
  else if(value==='no')return correctDialog(s,'complaint');
  else return finish(s,stage,c.clarification+' '+c.confirm);
 }else if(stage==='age'){
  const age=parseAge(raw);
  if(!age){if(value==='unknown')return finish(s,'needsReview',c.uncertain);return finish(s,'age',c.ageRetry);}
  Object.assign(s.form,age);s.ageConfirmed=false;
 }else if(stage==='confirmAge'){
  if(value==='yes')s.ageConfirmed=true;
  else if(value==='no')return correctDialog(s,'age');
  else return finish(s,stage,c.clarification+' '+c.confirm);
 }else if(warningKeys.includes(stage)){
  if(value===null)return finish(s,stage,c.clarification+' '+c[stage]);
  s.answers[stage]=value;
  if(value==='yes'){s.form.urgent.push('reported-emergency');return finish(s,'urgent',c.urgent);}
  if(value==='unknown')return finish(s,'needsReview',c.uncertain);
 }else if(stage==='fever'||stage==='abdominal'){
  if(value===null)return finish(s,stage,c.clarification+' '+c[stage]);
  s.answers[stage]=value;s.symptoms[stage]=value;
 }else if(stage==='confirmSummary'){
  if(value==='yes')return finish(s,'done',c.done);
  if(value==='no')return finish(s,'correction',c.correction);
  return finish(s,stage,c.clarification+' '+c.summaryQuestion);
 }else if(stage==='temperatureUnit'){
  if(/celsius|fahrenheit|centigrade|செல்சியஸ்|ஃபாரன்ஹீட்|सेल्सियस|फ़ारेनहाइट|फारेनहाइट/i.test(raw)||value==='unknown'){
   s.answers.temperature=s.pendingTemperature+' · '+(value==='unknown'?c.unknown:raw);delete s.pendingTemperature;
  }else return finish(s,stage,c.temperatureUnit);
 }else {
  if(['conditions','medicines','allergies'].includes(stage)&&value==='yes')return finish(s,stage,c.moreDetails);
  if(stage==='temperature'&&/\d/.test(raw)&&!/celsius|fahrenheit|centigrade|(?:°\s*|\d\s*)[cf]\b|செல்சியஸ்|ஃபாரன்ஹீட்|सेल्सियस|फ़ारेनहाइट|फारेनहाइट/i.test(raw)){s.pendingTemperature=raw;return finish(s,'temperatureUnit',c.temperatureUnit);}
  s.answers[stage]=value==='unknown'?'unknown':raw;
  if(stage==='pregnancy'&&(value==='yes'||!negated(raw.toLowerCase())&&/\b(?:i am|i’m|im) pregnant\b|கர்ப்பமாக இருக்கிறேன்|मैं गर्भवती/.test(raw.toLowerCase())))return finish(s,'needsReview',c.pregnancyHelp);
  // Newly mentioned symptoms lead to the relevant missing follow-ups.
  const mentions=symptomMentions(raw);
  for(const key of ['fever','abdominal'])if(mentions[key]==='yes'&&s.symptoms[key]!=='yes'){s.symptoms[key]='yes';delete s.answers[key];}
 }
 return plan(s);
}
export function conversationNotes(s){
 return {schemaVersion:DIALOG_VERSION,createdAt:new Date().toISOString(),purpose:'Patient-reported conversation; not diagnosis or test order',clinicalUseValidated:false,completed:s.stage==='done',patientConfirmed:s.stage==='done',outcome:s.stage,patientContext:{age:s.form.age||null,ageUnit:s.form.ageUnit,reporter:s.form.reporter,language:s.languageSelection?.locked?s.language:null},languageSelection:s.languageSelection||null,patientReported:{...s.answers},symptoms:{...s.symptoms},warningChecks:s.requiredWarnings.map(key=>({question:key,answer:s.answers[key]||'not-answered'})),transcript:s.turns,measurements:[],diagnosticTestsOrdered:[],clinicalInterpretation:null,readingsImported:false};
}
