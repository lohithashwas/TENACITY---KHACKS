import './globals.css';
import './card-tap-welcome.css';
import './account.css';

export const metadata = {
  title: 'MediKit | Connected preventive care',
  description: 'A connected health platform for people and care teams.'
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
