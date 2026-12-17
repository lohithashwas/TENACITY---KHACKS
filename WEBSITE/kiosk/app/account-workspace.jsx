'use client';

import { Icon } from './components';
import { PortalShell, RequireRole, useSession } from './portal-shell';

export default function AccountWorkspace({ role }) {
  const session = useSession();
  return <RequireRole role={role}><PortalShell role={role} title={role === 'doctor' ? 'Your care workspace' : role === 'admin' ? 'Your operations workspace' : 'Your health space'} subtitle="Your profile and workspace navigation in one place.">
    <div className="portal-content"><section className="account-profile-card"><span className="brand-mark"><Icon name="user"/></span><span className="eyebrow">SIGNED-IN PROFILE</span><h2>Welcome, {session?.name || 'there'}.</h2><dl><div><dt>Email</dt><dd>{session?.email || '—'}</dd></div><div><dt>Workspace</dt><dd>{role === 'doctor' ? 'Clinician' : role === 'admin' ? 'Administrator' : 'Patient'}</dd></div><div><dt>Session</dt><dd>This browser</dd></div></dl><p>Local preview access does not grant access to clinical records or backend services.</p></section></div>
  </PortalShell></RequireRole>;
}
