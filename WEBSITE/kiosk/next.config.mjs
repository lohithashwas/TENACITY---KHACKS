export function apiRewrites(value = '') {
  if (!value.trim()) return [];
  let origin;
  try { origin = new URL(value.trim()); } catch { throw new Error('KIOSK_API_ORIGIN must be an HTTP(S) origin.'); }
  if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password || origin.search || origin.hash || origin.pathname !== '/') {
    throw new Error('KIOSK_API_ORIGIN must contain only an HTTP(S) origin, without credentials, a path or query.');
  }
  return [{ source: '/api/:path*', destination: `${origin.origin}/api/:path*` }];
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  distDir: process.env.NEXT_DIST_DIR || '.next',
  async rewrites() { return apiRewrites(process.env.KIOSK_API_ORIGIN || ''); }
};

export default nextConfig;
