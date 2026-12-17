export const destinations = [
  {label:'Medicines & nearby care',href:'/portal/care',keywords:'order prescription pharmacy medicine delivery scan imaging MRI CT ultrasound lab blood test nearby Sriperumbudur Pennalur Oragadam care orders மருந்து ஸ்கேன் दवा स्कैन'},
  { label: 'Dashboard', href: '/portal', doctor: '/doctor', keywords: 'home overview dashboard my health summary start முகப்பு होम హోమ్' },
  { label: 'Health checks', href: '/screening', keywords: 'screening checkup check up tests assessment wellness symptoms பரிசோதனை जांच పరీక్ష' },
  { label: 'Appointments', href: '/appointments', doctor: '/doctor/appointments', keywords: 'appointment appointments consultation booking book doctor schedule visit meet clinician சந்திப்பு अपॉइंटमेंट అపాయింట్‌మెంట్' },
  { label: 'Messages', href: '/portal/messages', doctor: '/doctor/messages', keywords: 'message messages inbox chat conversation contact care team send text செய்தி संदेश సందేశాలు' },
  { label: 'Live device', href: '/portal/live-device', keywords: 'device sensor readings vitals live monitor temperature oxygen pulse oximeter hardware நேரடி சாதனம் लाइव डिवाइस' },
  { label: 'Health history', href: '/portal/health-history', keywords: 'history reports records previous past results trends medical history vital history data log saved readings சுகாதார வரலாறு स्वास्थ्य इतिहास' },
  { label: 'Patients', href: '/doctor/patients', onlyDoctor: true, keywords: 'patients patient list people care group profiles directory' },
  { label: 'Medicines', href: '/portal#medicines', keywords: 'medicine medicines medication prescription pills tablets treatment plan' },
  { label: 'ABHA health record', href: '/portal#abha', keywords: 'abha health id identity health card' },
  { label: 'Website home', href: '/', keywords: 'website landing about medikit solutions' },
];
export function normalizeQuery(value) { return String(value || '').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim(); }
export function findDestinations(query, role = 'patient') {
  const words = normalizeQuery(query).split(' ').filter(w => w && !['please','open','show','my','me','the','to','go','i','want','see','page'].includes(w));
  return destinations.filter(d => !d.onlyDoctor || role === 'doctor').map(d => {
    const terms = normalizeQuery(d.label + ' ' + d.keywords).split(' ');
    return { ...d, href: role === 'doctor' && d.doctor ? d.doctor : d.href, score: words.reduce((n,w) => n + (terms.includes(w) ? 3 : w.length > 3 && terms.some(t => t.startsWith(w)) ? 1 : 0), 0) };
  }).filter(d => !words.length || d.score > 0).sort((a,b) => b.score-a.score);
}
