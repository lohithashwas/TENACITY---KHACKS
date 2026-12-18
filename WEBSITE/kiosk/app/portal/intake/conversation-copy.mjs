// Speak directly to the person answering; use caregiver wording only when selected.
export function conversationCopy(language = 'en', reporter = 'self', fever = 'unknown') {
 const caregiver = reporter === 'caregiver';
 const copy = {
  en: {
   age: caregiver ? 'How old is the person you’re helping?' : 'How old are you?',
   fever: caregiver ? 'Do they have a fever?' : 'Do you have a fever?',
   questions: caregiver
    ? ['Tell me what’s been bothering them.', fever === 'yes' ? 'When did their fever start?' : 'When did this start?', 'How is this affecting their usual activities?', 'Have you noticed any other symptoms?', 'Do they have any health conditions I should know about?', 'Are they taking any medicines?', 'Do they have any allergies?']
    : ['Tell me what’s been bothering you.', fever === 'yes' ? 'When did your fever start?' : 'When did this start?', 'How is this affecting your day?', 'Have you noticed any other symptoms?', 'Do you have any health conditions I should know about?', 'Are you taking any medicines?', 'Do you have any allergies?'],
  },
  ta: {
   age: caregiver ? 'நீங்கள் உதவும் நபருக்கு என்ன வயது?' : 'உங்களுக்கு என்ன வயது?',
   fever: caregiver ? 'அவருக்குக் காய்ச்சல் இருக்கிறதா?' : 'உங்களுக்குக் காய்ச்சல் இருக்கிறதா?',
   questions: caregiver
    ? ['அவருக்கு என்ன பிரச்சனை என்று சொல்லுங்கள்.', fever === 'yes' ? 'அவருக்குக் காய்ச்சல் எப்போது தொடங்கியது?' : 'இது எப்போது தொடங்கியது?', 'இது அவருடைய அன்றாட வேலைகளை எப்படிப் பாதிக்கிறது?', 'வேறு ஏதேனும் அறிகுறிகளைக் கவனித்தீர்களா?', 'அவருக்கு ஏற்கனவே ஏதேனும் உடல்நலப் பிரச்சனைகள் உள்ளனவா?', 'அவர் ஏதேனும் மருந்துகள் எடுத்துக்கொள்கிறாரா?', 'அவருக்கு ஏதேனும் ஒவ்வாமை இருக்கிறதா?']
    : ['உங்களுக்கு என்ன பிரச்சனை என்று சொல்லுங்கள்.', fever === 'yes' ? 'உங்களுக்குக் காய்ச்சல் எப்போது தொடங்கியது?' : 'இது எப்போது தொடங்கியது?', 'இது உங்கள் அன்றாட வேலைகளை எப்படிப் பாதிக்கிறது?', 'வேறு ஏதேனும் அறிகுறிகளைக் கவனித்தீர்களா?', 'உங்களுக்கு ஏற்கனவே ஏதேனும் உடல்நலப் பிரச்சனைகள் உள்ளனவா?', 'நீங்கள் ஏதேனும் மருந்துகள் எடுத்துக்கொள்கிறீர்களா?', 'உங்களுக்கு ஏதேனும் ஒவ்வாமை இருக்கிறதா?'],
  },
  hi: {
   age: caregiver ? 'आप जिनकी मदद कर रहे हैं, उनकी उम्र कितनी है?' : 'आपकी उम्र कितनी है?',
   fever: caregiver ? 'क्या उन्हें बुखार है?' : 'क्या आपको बुखार है?',
   questions: caregiver
    ? ['बताइए, उन्हें क्या परेशानी हो रही है?', fever === 'yes' ? 'उनका बुखार कब शुरू हुआ?' : 'यह कब शुरू हुआ?', 'इससे उनके रोज़ के कामों पर क्या असर पड़ रहा है?', 'क्या आपने कोई और लक्षण देखे हैं?', 'क्या उन्हें पहले से कोई स्वास्थ्य समस्या है?', 'क्या वे कोई दवाइयाँ ले रहे हैं?', 'क्या उन्हें कोई एलर्जी है?']
    : ['बताइए, आपको क्या परेशानी हो रही है?', fever === 'yes' ? 'आपका बुखार कब शुरू हुआ?' : 'यह कब शुरू हुआ?', 'इससे आपके रोज़ के कामों पर क्या असर पड़ रहा है?', 'क्या आपने कोई और लक्षण देखे हैं?', 'क्या आपको पहले से कोई स्वास्थ्य समस्या है?', 'क्या आप कोई दवाइयाँ ले रहे हैं?', 'क्या आपको कोई एलर्जी है?'],
  },
 };
 return copy[language] || copy.en;
}
