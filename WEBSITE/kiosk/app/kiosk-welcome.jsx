import Link from 'next/link';
import { Icon } from './components';

export default function KioskWelcome() {
  return <section className="card-tap-welcome" aria-labelledby="card-tap-title">
    <div className="card-tap-copy">
      <span className="eyebrow">YOUR HEALTH SPACE STARTS HERE</span>
      <h1 id="card-tap-title">Tap your ABHA card</h1>
      <p className="card-tap-description">Hold your card near the RFID reader to get started.</p>
      <ol className="card-tap-steps">{['Tap your card', 'Find your profile', 'Open your health space'].map((step, index) => <li key={step}><span>{index + 1}</span>{step}</li>)}</ol>
      <div className="card-reader-status" role="status"><b>Card reader connection pending</b><p>Card sign-in will be available once the reader is connected. You can sign in below for now.</p></div>
      <Link className="text-link" href="/signin">Sign in instead <Icon name="arrow" size={17}/></Link>
    </div>
    <div className="card-tap-art" aria-hidden="true">
      <div className="card-tap-halo"/>
      <div className="abha-tap-card"><div><span className="brand-mark"><Icon name="cross" size={22}/></span><b>ABHA</b><Icon name="shield" size={22}/></div><span className="card-chip"/><span className="card-placeholder wide"/><span className="card-placeholder"/><small>HEALTH CARD</small></div>
      <div className="tap-signal"><i/><i/><i/></div>
      <div className="rfid-reader"><div className="reader-pad"><Icon name="pulse" size={36}/><span>TAP HERE</span></div><span className="reader-light"/><small>RFID CARD READER</small></div>
    </div>
  </section>;
}
