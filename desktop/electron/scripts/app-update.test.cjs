const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const { downloadInstaller, installerFileName } = require('../lib/app-update.js');

test('installerFileName prefers the download url basename', () => {
  assert.equal(
    installerFileName('https://cdn.example.com/releases/JOMALL裁片工坊安装包.exe', '1.2.0'),
    'JOMALL裁片工坊安装包.exe',
  );
});

test('downloadInstaller follows one redirect and writes the file', async () => {
  let hits = 0;
  const payload = Buffer.from('installer-bytes');
  const server = http.createServer((req, res) => {
    hits += 1;
    if (req.url === '/meta') {
      res.writeHead(302, { Location: '/pkg.exe' });
      res.end();
      return;
    }
    res.writeHead(200, {
      'Content-Type': 'application/octet-stream',
      'Content-Length': payload.length,
    });
    res.end(payload);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'garment-update-'));
  const dest = path.join(dir, 'pkg.exe');
  try {
    const { port } = server.address();
    const ratios = [];
    await downloadInstaller(`http://127.0.0.1:${port}/meta`, dest, {
      onProgress: (ratio) => ratios.push(ratio),
    });
    assert.equal(hits, 2);
    assert.equal(fs.readFileSync(dest).equals(payload), true);
    assert.equal(ratios.length > 0, true);
    assert.equal(ratios[ratios.length - 1], 1);
  } finally {
    await new Promise((resolve) => server.close(resolve));
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
