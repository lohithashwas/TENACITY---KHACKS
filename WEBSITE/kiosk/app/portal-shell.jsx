'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Brand, Icon } from './components';
import { readSession, roleHome } from './frontend-session.mjs';
import { LanguagePicker } from './i18n';

const navigation = {
  patient: [['/portal', 'grid', 'Overview'], ['/portal/intake', 'clipboard', 'Voice intake'], ['/portal/live-device', 'pulse', 'Live device'], ['/screening', 'clipboard', 'Health checks'], ['/portal/health-history', 'file', 'Health history'], ['/portal/care', 'cross', 'Medicines & nearby care'], ['/appointments', 'calendar', 'Appointments'], ['/portal/messages', 'message', 'Messages']],
  doctor: [['/doctor', 'grid', 'Dashboard'], ['/doctor/autocare', 'users', 'Care assignments'], ['/doctor/patients', 'users', 'Patients'], ['/doctor/appointments', 'calendar', 'Appointments'], ['/doctor/messages', 'message', 'Messages']],
  admin: [['/admin', 'grid', 'Operations dashboard'], ['/', 'cross', 'Kiosk home']]
};

export function useSession() {
  const [session, setSession] = useState(null);
  useEffect(() => { setSession(readSession()); }, []);
  return session;
}

export function RequireRole({ children, role }) {
  const router = useRouter();
  const session = useSession();
  useEffect(() => {
    const current = readSession();
    if (!current) { router.replace(`/signin?role=${role}`); return; }
    if (current.role !== role) router.replace(roleHome(current.role));
  }, [role, router]);
  if (!session || session.role !== role) return <div className="app-loading"><span className="loading-mark"><Icon name="cross"/></span><p>Opening your workspace…</p></div>;
  return children;
}

export function PortalShell({ children, role = 'patient', title, subtitle, action }) {
  const router = useRouter(); const pathname = usePathname(); const session = useSession();
  const [mobileOpen, setMobileOpen] = useState(false); const [notifications, setNotifications] = useState(false);
  const workspace = role === 'doctor' ? 'Care workspace' : role === 'admin' ? 'Operations workspace' : 'My health';
  const signOut = () => { window.localStorage.removeItem('medikit-session'); router.push(`/signin?role=${role}`); };
  return <div className="portal-layout">
    {mobileOpen && <button className="mobile-nav-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)}/>}
    <aside className={mobileOpen ? 'portal-sidebar open' : 'portal-sidebar'}>
      <div className="sidebar-brand"><Brand/></div><div className="workspace-label">{workspace}</div>
      <nav className="portal-nav" aria-label="Workspace navigation">{navigation[role].map(([href, icon, label]) => <Link key={href} className={pathname === href ? 'active' : ''} href={href} onClick={() => setMobileOpen(false)}><Icon name={icon} size={18}/>{label}</Link>)}</nav>
      <div className="sidebar-bottom"><div className="help-card"><span><Icon name="shield" size={17}/></span><div><b>Your health record</b><p>{workspace}</p></div></div><button className="profile-chip" aria-label="Sign out" onClick={signOut}><span className="user-avatar">{session?.name?.charAt(0) || 'M'}</span><span><b>{session?.name || 'MediKit'}</b><small>{role === 'doctor' ? 'Clinician' : role}</small></span><Icon name="logout" size={16}/></button></div>
    </aside>
    <section className="portal-main"><header className="portal-header">
      <button aria-label="Toggle navigation" aria-expanded={mobileOpen} className="mobile-nav" onClick={() => setMobileOpen(value => !value)}><Icon name="menu"/></button>
      <div><p className="portal-breadcrumb">{workspace}</p><h1>{title}</h1>{subtitle && <p className="portal-subtitle">{subtitle}</p>}</div>
      <div className="portal-actions"><LanguagePicker compact/><button className="notification" aria-label="Notifications" aria-expanded={notifications} onClick={() => setNotifications(value => !value)}><Icon name="bell" size={19}/></button>{action}</div>
      {notifications && <section className="notification-panel" aria-label="Care shortcuts"><b>Your care shortcuts</b><p>Stay on top of your next step.</p><Link href={role === 'doctor' ? '/doctor/appointments' : role === 'admin' ? '/admin' : '/appointments'} onClick={() => setNotifications(false)}>View your workspace →</Link><Link href="/" onClick={() => setNotifications(false)}>Return to the kiosk →</Link><button className="soft-button" onClick={() => setNotifications(false)}>Dismiss</button></section>}
    </header>{children}</section>
  </div>;
}
