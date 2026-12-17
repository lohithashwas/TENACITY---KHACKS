import { voiceText } from './voice-translations.mjs';

export const flowCopy = {
  en: { title:'Voice-guided form', start:'Start voice guide', stop:'Stop voice guide', listen:'Listening…', speaking:'Reading…', ready:'Answer after the question. Say repeat, back, skip, or stop.', retry:'I could not match that answer. Please say an option name or its number.', review:'Please review your answers. Say confirm to submit, back to change the last answer, or stop to edit on screen.', confirm:'Confirm and submit', repeat:'Repeat', back:'Back', skip:'Skip', skipped:'Skipped', saved:'Answer selected', required:'This question needs an answer.', unavailable:'Microphone unavailable. Allow microphone access and try again in Chrome.', silence:'I did not hear an answer. Please try again.', paused:'Voice guide paused. Your answers are kept. Press Start to continue.', options:'Options', optional:'You may say skip.', noFields:'There is no voice-enabled form here. Open a form first.', fill:'Fill this form', done:'Your answers are ready.', manual:'Passwords and file uploads must be entered on screen.', failed:'Please check the highlighted fields before submitting.' },
  ta: { title:'குரல் வழிகாட்டி', start:'குரல் வழிகாட்டியைத் தொடங்கு', stop:'வழிகாட்டியை நிறுத்து', listen:'கேட்கிறது…', speaking:'படிக்கிறது…', ready:'கேள்விக்குப் பிறகு பதிலளிக்கவும். மீண்டும், பின்னால், தவிர் அல்லது நிறுத்து என்று சொல்லலாம்.', retry:'பதில் புரியவில்லை. விருப்பத்தின் பெயர் அல்லது எண்ணைச் சொல்லவும்.', review:'உங்கள் பதில்களை சரிபார்க்கவும். சமர்ப்பிக்க உறுதி, மாற்ற பின்னால், அல்லது நிறுத்து என்று சொல்லவும்.', confirm:'உறுதிசெய்து சமர்ப்பி', repeat:'மீண்டும்', back:'பின்னால்', skip:'தவிர்', skipped:'தவிர்க்கப்பட்டது', saved:'பதில் தேர்ந்தெடுக்கப்பட்டது', required:'இந்தக் கேள்விக்கு பதில் தேவை.', unavailable:'மைக்ரோஃபோன் கிடைக்கவில்லை. அனுமதி அளித்து Chrome இல் முயற்சிக்கவும்.', silence:'பதில் கேட்கவில்லை. மீண்டும் சொல்லவும்.', paused:'வழிகாட்டி இடைநிறுத்தப்பட்டது. பதில்கள் உள்ளன. தொடர தொடங்கு அழுத்தவும்.', options:'விருப்பங்கள்', optional:'தவிர் என்று சொல்லலாம்.', noFields:'இங்கே குரல் படிவம் இல்லை. முதலில் படிவத்தைத் திறக்கவும்.', fill:'படிவத்தை நிரப்பு', done:'உங்கள் பதில்கள் தயார்.', manual:'கடவுச்சொல் மற்றும் கோப்புகளை திரையில் உள்ளிடவும்.', failed:'சமர்ப்பிப்பதற்கு முன் குறிக்கப்பட்ட புலங்களை சரிபார்க்கவும்.' },
  hi: { title:'आवाज़ से फॉर्म भरें', start:'वॉइस गाइड शुरू करें', stop:'वॉइस गाइड रोकें', listen:'सुन रहा हूँ…', speaking:'पढ़ रहा हूँ…', ready:'प्रश्न के बाद जवाब दें। दोहराओ, पीछे, छोड़ो या रुको कहें।', retry:'उत्तर समझ नहीं आया। विकल्प का नाम या नंबर बोलें।', review:'अपने उत्तर जांचें। जमा करने के लिए पुष्टि, बदलने के लिए पीछे, या स्क्रीन पर बदलने के लिए रुको कहें।', confirm:'पुष्टि करके जमा करें', repeat:'दोहराओ', back:'पीछे', skip:'छोड़ो', skipped:'छोड़ा गया', saved:'उत्तर चुना गया', required:'इस प्रश्न का उत्तर जरूरी है।', unavailable:'माइक्रोफ़ोन उपलब्ध नहीं है। अनुमति देकर Chrome में फिर कोशिश करें।', silence:'उत्तर सुनाई नहीं दिया। फिर बोलें।', paused:'वॉइस गाइड रुका है। उत्तर सुरक्षित हैं। जारी रखने के लिए शुरू करें दबाएं।', options:'विकल्प', optional:'आप छोड़ो कह सकते हैं।', noFields:'यहाँ वॉइस फॉर्म नहीं है। पहले फॉर्म खोलें।', fill:'यह फॉर्म भरें', done:'आपके उत्तर तैयार हैं।', manual:'पासवर्ड और फाइल स्क्रीन पर दर्ज करें।', failed:'जमा करने से पहले चिह्नित फ़ील्ड जांचें।' },
};
export const normalize = value => String(value).normalize('NFKC').toLowerCase().replace(/[.,!?।:;“”"']/gu,' ').replace(/\s+/gu,' ').trim();
const digits = ['०१२३४५६७८९','௦௧௨௩௪௫௬௭௮௯','٠١٢٣٤٥٦٧٨٩'];
const units = {zero:0,one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10,eleven:11,twelve:12,thirteen:13,fourteen:14,fifteen:15,sixteen:16,seventeen:17,eighteen:18,nineteen:19,twenty:20,thirty:30,forty:40,fifty:50,sixty:60,seventy:70,eighty:80,ninety:90,'பூஜ்ஜியம்':0,'பூஜ்யம்':0,'ஒன்று':1,'ஒரு':1,'இரண்டு':2,'மூன்று':3,'நான்கு':4,'ஐந்து':5,'ஆறு':6,'ஏழு':7,'எட்டு':8,'ஒன்பது':9,'பத்து':10,'शून्य':0,'एक':1,'दो':2,'तीन':3,'चार':4,'पांच':5,'पाँच':5,'छह':6,'छः':6,'सात':7,'आठ':8,'नौ':9,'दस':10};
export function spokenNumber(raw) {
  let text=String(raw).toLowerCase();
  for(const set of digits) [...set].forEach((d,i)=>{text=text.replaceAll(d,String(i));});
  text=text.replace(/point|decimal|புள்ளி|दशमलव/gu,'.').trim();
  if (/^-?\d+(?:\s*\.\s*\d+)?[.!]?$/u.test(text)) return Number(text.replace(/\s/g,'').replace(/\.$/,''));
  const halves=text.replace(/-/g,' ').split('.'); if(halves.length>2)return null;
  function integer(part){
    const tokens=part.trim().split(/\s+/).filter(w=>w!=='and');
    if(tokens.every(t=>/^\d$/.test(t))) return Number(tokens.join(''));
    let sum=0,last=null;
    for(const token of tokens){
      if(token==='hundred' && sum>0 && sum<10){sum*=100;last=100;continue;}
      const n=units[token];if(n===undefined)return null;
      if(last!==null && last<20)return null;
      sum+=n;last=n;
    }
    return tokens.length?sum:null;
  }
  const whole=integer(halves[0]);if(whole===null)return null;
  if(halves.length===1)return whole;
  const decimals=halves[1].trim().split(/\s+/).map(w=>/^\d+$/.test(w)?w:units[w]!==undefined&&units[w]<10?String(units[w]):null);
  return decimals.includes(null)||!decimals.length?null:Number(whole+'.'+decimals.join(''));
}
export function flowCommand(raw) {
  const v=normalize(raw);
  const commands={stop:['stop','stop listening','mic off','cancel','நிறுத்து','ரத்து','ரத்துசெய்','மைக் அணை','रुको','बंद करो','माइक बंद','रद्द'],repeat:['repeat','repeat question','again','மீண்டும்','மீண்டும் சொல்லவும்','दोहराओ','दोहराएं','फिर से'],back:['back','go back','previous','பின்னால்','முந்தைய','पीछे','वापस'],skip:['skip','skip question','தவிர்','स्किप','छोड़ो'],confirm:['confirm','confirm submit','submit','yes confirm','உறுதி','உறுதிசெய்','சமர்ப்பி','पुष्टि','पुष्टि करें','जमा करो']};
  return Object.entries(commands).find(([,words])=>words.includes(v))?.[0]||null;
}
// Shared by every guided select and health-check question. Match whole words,
// never arbitrary substrings ("Ann" must not select "Anika").
export function voiceOptionMatches(options, raw, language='en') {
  const clean = text => normalize(text)
    .replace(/^(?:(?:please|i choose|i select|i want|i would like|my answer is|select|choose|pick)\s+)+/u, '')
    .replace(/\s+please$/u, '')
    .replace(/^(?:dr|doctor|mr|mrs|ms)\s+/u, '').trim();
  const answer = clean(raw);
  if (!answer) return [];
  const labels = option => [option, voiceText(option, language)].map(clean);
  const exact = options.filter(option => labels(option).includes(answer));
  if (exact.length) return exact;
  const tokens = answer.split(/[^\p{L}\p{M}\p{N}]+/u).filter(Boolean);
  // Numbers retain their existing option-number semantics. Generic titles,
  // negated requests, and mixed choices must not silently select an answer.
  if (!tokens.length || tokens.some(t => /\p{N}/u.test(t)) || tokens.some(t => ['dr','doctor','mr','mrs','ms','not','no','dont','don','instead','except'].includes(t))) return [];
  return options.filter(option => labels(option).some(label => {
    const words = label.split(/[^\p{L}\p{M}\p{N}]+/u).filter(Boolean);
    if (words.some(w => ['not','no','without'].includes(w))) return false;
    return tokens.every(token => words.includes(token));
  }));
}

export function voiceAnswerRetry(question, raw, language='en') {
  const matches = question?.options ? [...new Set([...voiceOptionMatches(question.options, raw, language), ...quantityOptionMatches(question.options, raw)])] : [];
  if (matches.length < 2) return (flowCopy[language] || flowCopy.en).retry;
  const prompt = ({en:'That matches more than one option. Please say the full name or option number.',ta:'ஒன்றுக்கும் மேற்பட்ட விருப்பங்கள் பொருந்துகின்றன. முழுப் பெயர் அல்லது விருப்ப எண்ணைச் சொல்லவும்.',hi:'एक से अधिक विकल्प मिले। पूरा नाम या विकल्प नंबर बोलें।'})[language] || 'That matches more than one option. Please say the full name or option number.';
  return `${prompt} ${matches.map(option => `${question.options.indexOf(option)+1}. ${voiceText(option,language)}`).join('. ')}.`;
}
export function spokenOptionNumber(raw) {
  let text=normalize(raw).replace(/^(?:(?:please|i choose|i select|select|choose|pick|my answer is|the)\s+)+/u,'').replace(/\s+please$/u,'');
  const explicit=/^(?:option|options|number|choice|விருப்பம்|எண்|विकल्प|नंबर)\s+/u.test(text);
  text=text.replace(/^(?:option|options|choice|விருப்பம்|विकल्प)\s+/u,'').replace(/^(?:number|no|எண்|नंबर)\s+/u,'').replace(/\s+(?:option|choice)$/u,'');
  const ordinals={first:1,second:2,third:3,fourth:4,fifth:5,sixth:6,'1st':1,'2nd':2,'3rd':3,'4th':4,'முதல்':1,'இரண்டாவது':2,'மூன்றாவது':3,'पहला':1,'दूसरा':2,'तीसरा':3,'चौथा':4};
  if(Object.hasOwn(ordinals,text))return ordinals[text];
  if(explicit && Object.hasOwn({won:1,to:2,too:2,tree:3,for:4},text))return {won:1,to:2,too:2,tree:3,for:4}[text];
  return spokenNumber(text);
}

// Interpret a quantity with its unit against actual ranges, not token overlap.
// For example six hours is in 6–7 hours, but not in Less than 6 hours.
export function quantityOptionMatches(options, raw) {
  const text=String(raw).toLowerCase().trim().replace(/[.!?]+$/u,'').replace(/^(?:i sleep|i get|i have|about|around)\s+/u,'');
  const answer=text.match(/^(.+?)\s+(hours?|hrs?|days?|servings?)(?:\s+(?:of sleep|a night|per night|each night|a week|per week|each week))?$/u);
  if(!answer)return [];
  const amount=spokenNumber(answer[1]);if(amount===null)return [];
  const unit=answer[2].replace(/^hrs?$/u,'hour').replace(/s$/u,'');
  return options.filter(option=>{
    const label=String(option).toLowerCase();
    if(!new RegExp('\\b'+unit+'s?\\b','u').test(label))return false;
    const range=label.match(/(\d+(?:\.\d+)?)\s*[–—-]\s*(\d+(?:\.\d+)?)/u);
    if(range)return amount>=Number(range[1])&&amount<=Number(range[2]);
    const limit=label.match(/(\d+(?:\.\d+)?)/u);if(!limit)return false;
    const n=Number(limit[1]);
    if(/less than|under|below/u.test(label))return amount<n;
    if(/more than|over|above/u.test(label))return amount>n;
    if(/\+|at least|or more/u.test(label))return amount>=n;
    return amount===n;
  });
}
function numericOptionLabel(raw) {
  return normalize(raw).replace(/[–—-]/gu,' to ').replace(/\b(zero|one|two|three|four|five|six|seven|eight|nine|ten)\b/gu,word=>String(units[word])).replace(/\s+/gu,' ').trim();
}
export function parseVoiceAnswer(question, raw, language='en') {
  const value=normalize(raw); if(!value)return null;
  if(question.options){
    const options=question.options;
    const candidates=options.filter(option=>[option,voiceText(option,language)].some(label=>normalize(label)===value));
    if(candidates.length===1)return candidates[0];
    const number=spokenOptionNumber(raw);
    if(Number.isInteger(number)&&number>=1&&number<=options.length)return options[number-1];
    const numericLabels=options.filter(option=>numericOptionLabel(option)===numericOptionLabel(raw));
    if(numericLabels.length===1)return numericLabels[0];
    const quantityMatches=quantityOptionMatches(options,raw);
    if(quantityMatches.length)return quantityMatches.length===1?quantityMatches[0]:null;
    // Only remove an explicit answer prefix. Negation and mixed answers must be retried.
    const answer=value.replace(/^(i choose|my answer is|select)\s+/u,'');
    const exact=options.filter(option=>[option,voiceText(option,language)].some(label=>answer===normalize(label)));
    if(exact.length===1)return exact[0];
    const keywordMatches=voiceOptionMatches(options,raw,language);
    return keywordMatches.length===1?keywordMatches[0]:null;
  }
  if(question.type==='number'){
    const n=spokenNumber(raw);if(n===null||!Number.isFinite(n))return null;
    const bounds={age:[1,120],bmi:[8,90],activity:[0,7],ph:[4,9]};
    const [min,max]=bounds[question.key]||[question.min??-Infinity,question.max??Infinity];
    if(n<min||n>max||(['age','activity'].includes(question.key)&&!Number.isInteger(n)))return null;
    return String(n);
  }
  if(question.key==='reading'){
    const parts=String(raw).split(/\s*(?:\/|over|மேல்|बटे)\s*/u);
    if(parts.length!==2)return null;
    const values=parts.map(spokenNumber);
    return values.every(n=>Number.isInteger(n)&&n>0&&n<350)&&values[0]>values[1]?values.join('/'):null;
  }
  if(question.type==='date'){
    let text=String(raw).trim().toLowerCase();
    for(const set of digits)[...set].forEach((d,i)=>{text=text.replaceAll(d,String(i));});
    const relative={today:0,tomorrow:1,'இன்று':0,'நாளை':1,'आज':0,'कल':1};
    if(Object.hasOwn(relative,text)){const day=new Date();day.setDate(day.getDate()+relative[text]);text=`${day.getFullYear()}-${String(day.getMonth()+1).padStart(2,'0')}-${String(day.getDate()).padStart(2,'0')}`;}
    if(!/^\d{4}-\d{2}-\d{2}$/.test(text))return null;
    const date=new Date(text+'T00:00:00Z');
    if(!Number.isFinite(date.getTime())||date.toISOString().slice(0,10)!==text)return null;
    if(question.min&&text<question.min||question.max&&text>question.max)return null;
    return text;
  }
  if(question.type==='email'){
    const email=String(raw).toLowerCase().replace(/\s+at\s+/g,'@').replace(/\s+dot\s+/g,'.').replace(/\s+/g,'');
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)?email:null;
  }
  return String(raw).trim();
}
export function questionPrompt(question,language){
  const copy=flowCopy[language]||flowCopy.en;
  const options=question.options?.map((option,index)=>`${index+1}. ${voiceText(option,language)}`).join('. ');
  const dates={en:'Say today, tomorrow, or a date as year, month, day, for example 2026-10-10.',ta:'இன்று, நாளை, அல்லது ஆண்டு மாதம் நாள் வரிசையில் தேதியைச் சொல்லவும்.',hi:'आज, कल, या साल महीने दिन के क्रम में तारीख बोलें।'};
  return `${voiceText(question.label,language)}. ${options?copy.options+': '+options+'. ':''}${question.type==='date'?(dates[language]||dates.en)+' ':''}${!question.required&&!question.options?copy.optional:''}`;
}
