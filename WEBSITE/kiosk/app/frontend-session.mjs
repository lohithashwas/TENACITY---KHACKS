const roles = ['patient', 'doctor', 'admin'];

export function roleHome(role) {
  return role === 'admin' ? '/admin' : role === 'doctor' ? '/doctor' : '/portal';
}

// Browser preview state only. Backend APIs must verify identity independently.
export function readSession() {
  try {
    const session = JSON.parse(window.localStorage.getItem('medikit-session') || 'null');
    return session && roles.includes(session.role) && typeof session.name === 'string' && typeof session.email === 'string' ? session : null;
  } catch { return null; }
}

export function readAccounts() {
  try {
    const accounts = JSON.parse(window.localStorage.getItem('medikit-users') || '[]');
    return Array.isArray(accounts) ? accounts.filter(account => account && ['patient', 'doctor'].includes(account.role) && typeof account.name === 'string' && typeof account.email === 'string' && typeof account.password === 'string') : [];
  } catch { return []; }
}
