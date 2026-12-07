const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('http');
const { buildLoginPayload, postLogin, readAuthBase } = require('../lib/auth-login.js');

test('desktop login payload forces the tenant realm', () => {
  const built = buildLoginPayload({ realm: 'ops', tenantName: ' test ', account: ' admin ', password: '123456' });
  assert.deepEqual(built.body, {
    realm: 'tenant',
    tenantName: 'test',
    account: 'admin',
    password: '123456',
  });
});

test('auth base prefers the environment over the file', () => {
  assert.equal(
    readAuthBase(null, { GARMENT_AUTH_BASE_URL: 'https://erp.example.com' }),
    'https://erp.example.com',
  );
});

test('postLogin sends the fixed body to /auth/login', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      seen = { path: req.url, body: JSON.parse(Buffer.concat(chunks).toString('utf8')) };
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ token: 'issued', user: { name: 'admin' } }));
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await postLogin(`http://127.0.0.1:${port}`, {
      tenantName: 'test',
      account: 'admin',
      password: '123456',
    });
    assert.equal(result.ok, true);
    assert.equal(result.body.token, 'issued');
    assert.equal(seen.path, '/auth/login');
    assert.equal(seen.body.realm, 'tenant');
    assert.equal(seen.body.password, '123456');
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
