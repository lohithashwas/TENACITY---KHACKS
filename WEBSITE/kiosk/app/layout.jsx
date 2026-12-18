import './globals.css';
import './card-tap-welcome.css';
import './account.css';
import './i18n.css';
import './kiosk-map.css';
import './voice-test-guide.css';
import { I18nProvider, AuthLanguagePicker, SectionSpeechAssistant } from './i18n';
import './dedicated-dashboard.css';
import './interactive.css';
import VitalLogService from './vital-log-service';
import './voice-assistant.css';
import './care-dashboard.css';
import { VoiceAssistant } from './voice-assistant';
import VoiceFormGuide from './voice-form-guide';
import VoiceJourney from './voice-journey.jsx';
import SiteFinder from './site-finder';

export const metadata = {
  title: 'MediKit | Connected preventive care',
  description: 'A connected health platform for people and care teams.'
};

export default function RootLayout({ children }) {
  return <html lang="en"><body><I18nProvider><AuthLanguagePicker/><SectionSpeechAssistant/>{children}<VoiceFormGuide/><VoiceJourney/><VoiceAssistant/><SiteFinder/><VitalLogService/></I18nProvider></body></html>;
}
