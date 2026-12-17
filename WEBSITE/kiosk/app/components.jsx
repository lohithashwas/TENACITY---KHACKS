import Link from 'next/link';

export function Icon({ name, size = 20, stroke = 1.9 }) {
  const paths = {
    cross: <><path d="M12 3v18M3 12h18" /></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
    arrowUp: <><path d="M5 12h14M13 18l6-6-6-6" /></>,
    check: <path d="m5 12 4.2 4L19 6.5" />,
    heart: <path d="M20.8 8.5c0 6-8.8 10.9-8.8 10.9S3.2 14.5 3.2 8.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8.8 1.5Z" />,
    drop: <path d="M12 2.8S5.6 10.1 5.6 14.5a6.4 6.4 0 0 0 12.8 0C18.4 10.1 12 2.8 12 2.8Z" />,
    pulse: <path d="M3 12h4l2.2-5 4.1 10L16 12h5" />,
    wind: <><path d="M3 8h11a3 3 0 1 0-2.8-4" /><path d="M3 12h15a3 3 0 1 1-2.8 4" /><path d="M3 16h6" /></>,
    spark: <path d="m12 2 1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8L12 2Z" />,
    beaker: <><path d="M8 3h8M10 3v6l-5.6 8.5A2.7 2.7 0 0 0 6.7 21h10.6a2.7 2.7 0 0 0 2.3-3.5L14 9V3" /><path d="M7 16h10" /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M7 3v4M17 3v4M3 10h18" /></>,
    shield: <path d="M12 3 20 6v5c0 5-3.4 8.1-8 10-4.6-1.9-8-5-8-10V6l8-3Z" />,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    menu: <><path d="M4 7h16M4 12h16M4 17h16" /></>,
    download: <><path d="M12 3v12M7.5 10.5 12 15l4.5-4.5M5 21h14" /></>,
    user: <><circle cx="12" cy="8" r="4" /><path d="M4 21c.6-4 3.2-6 8-6s7.4 2 8 6" /></>,
    users: <><circle cx="9" cy="8" r="3" /><circle cx="17" cy="9" r="2.5" /><path d="M3.5 20c.4-3.6 2.4-5.5 5.5-5.5s5.1 1.9 5.5 5.5M15 15c2.8.1 4.7 1.7 5 4.6" /></>,
    grid: <><rect x="4" y="4" width="6" height="6" rx="1" /><rect x="14" y="4" width="6" height="6" rx="1" /><rect x="4" y="14" width="6" height="6" rx="1" /><rect x="14" y="14" width="6" height="6" rx="1" /></>,
    clipboard: <><rect x="6" y="4" width="12" height="17" rx="2" /><path d="M9 4.5V3h6v1.5M9 10h6M9 14h6" /></>,
    message: <path d="M21 11.5a8 8 0 0 1-8.4 8L7 22l1.5-4.1A8 8 0 1 1 21 11.5Z" />,
    settings: <><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.4 2.4-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-3.4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1-2.4-2.4.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H4.2v-3.4h.2a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1L8 5.2l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6v-.2h3.4V4a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1 2.4 2.4-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2V14H21a1.7 1.7 0 0 0-1.6 1Z" /></>,
    bell: <path d="M18 9a6 6 0 1 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 22h4" />,
    logout: <><path d="M10 5H5v14h5M14 8l4 4-4 4M18 12H9" /></>,
    search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></>,
    clock: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7v5l3.3 2" /></>,
    video: <><rect x="3" y="6" width="13" height="12" rx="2" /><path d="m16 10 5-3v10l-5-3" /></>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></>,
    file: <><path d="M6 3h8l4 4v14H6z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></>,
    trend: <><path d="m4 16 5-5 4 3 7-8" /><path d="M15 6h5v5" /></>,
    stethoscope: <><path d="M6 4v5a6 6 0 0 0 12 0V4M9 4v5M15 4v5M18 15a3 3 0 1 0 3 3v-3" /></>
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name] || paths.cross}</svg>;
}

export function Brand({ light = false }) {
  return <Link className={`brand${light ? ' light-brand' : ''}`} href="/"><span className="brand-mark"><Icon name="cross" size={20} /></span><span>medi<span>kit</span></span></Link>;
}
