const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { normalizeFeedUrl, readFeedUrl } = require('../lib/update-config.js');

test('feed url keeps only the origin and path', () => {
  assert.equal(normalizeFeedUrl('https://updates.example.com/workbench'), 'https://updates.example.com/workbench/');
  assert.equal(normalizeFeedUrl(''), '');
});

test('feed url rejects credentials', () => {
  assert.throws(() => normalizeFeedUrl('https://user:pass@updates.example.com/workbench'));
});

test('environment overrides the config file', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'feed-'));
  const file = path.join(dir, 'update-config.json');
  fs.writeFileSync(file, JSON.stringify({ feedUrl: 'https://file.example.com/a' }));
  assert.equal(
    readFeedUrl(file, { GARMENT_UPDATE_FEED_URL: 'https://env.example.com/b' }),
    'https://env.example.com/b/',
  );
  assert.equal(readFeedUrl(file, {}), 'https://file.example.com/a/');
});

test('empty feed disables update checks', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'feed-'));
  const file = path.join(dir, 'update-config.json');
  fs.writeFileSync(file, JSON.stringify({ feedUrl: '' }));
  assert.equal(readFeedUrl(file, {}), '');
});

test('platform-specific feed urls win over shared feedUrl', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'feed-'));
  const file = path.join(dir, 'update-config.json');
  fs.writeFileSync(file, JSON.stringify({
    feedUrl: 'https://shared.example.com/all',
    feedUrlWin: 'https://shared.example.com/win',
    feedUrlMac: 'https://shared.example.com/mac',
  }));
  assert.equal(readFeedUrl(file, {}, 'win32'), 'https://shared.example.com/win/');
  assert.equal(readFeedUrl(file, {}, 'darwin'), 'https://shared.example.com/mac/');
  assert.equal(readFeedUrl(file, {}, 'linux'), 'https://shared.example.com/all/');
});
