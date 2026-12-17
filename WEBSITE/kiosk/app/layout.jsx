import './globals.css';
import './card-tap-welcome.css';
import './account.css';
import './i18n.css';
import './kiosk-map.css';
import './voice-test-guide.css';
import { I18nProvider } from './i18n';
import './dedicated-dashboard.css';
import './interactive.css';
import VitalLogService from './vital-log-service';

export const metadata = {
  title: 'MediKit | Connected preventive care',
  description: 'A connected health platform for people and care teams.'
};

export default function RootLayout({ children }) {
  return <html lang="en"><body><I18nProvider>{children}<VitalLogService/></I18nProvider></body></html>;
}
