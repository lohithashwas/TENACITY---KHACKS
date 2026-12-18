import test from 'node:test';
import assert from 'node:assert/strict';
import { apiRewrites } from '../next.config.mjs';

test('frontend preview does not proxy API traffic by default', () => {
  assert.deepEqual(apiRewrites(), []); assert.deepEqual(apiRewrites('  '), []);
});
test('configured APIs remain on same-origin browser paths', () => {
  assert.deepEqual(apiRewrites('http://127.0.0.1:3002'), [{ source: '/api/:path*', destination: 'http://127.0.0.1:3002/api/:path*' }]);
  assert.deepEqual(apiRewrites('https://api.example.test/'), [{ source: '/api/:path*', destination: 'https://api.example.test/api/:path*' }]);
});
test('API origins reject credential-bearing or ambiguous destinations', () => {
  for (const value of ['invalid', 'file:///etc/passwd', 'https://user:password@example.test', 'https://example.test/api', 'https://example.test?token=secret', 'https://example.test/#token']) assert.throws(() => apiRewrites(value));
});
