'use strict';

const fs = require('fs');

function normalizeFeedUrl(value) {
  const text = String(value || '').trim();
  if (!text) return '';
  const url = new URL(text);
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new Error('更新地址必须是 http 或 https');
  }
  if (url.username || url.password) {
    throw new Error('更新地址不能带账号密码');
  }
  return url.href.replace(/\/?$/, '/');
}

function platformFeedKey(platform) {
  const name = String(platform || process.platform || '');
  if (name === 'darwin') return 'feedUrlMac';
  if (name === 'win32') return 'feedUrlWin';
  return '';
}

function readFeedUrl(configPath, env, platform) {
  const source = env || process.env;
  const fromEnv = source.GARMENT_UPDATE_FEED_URL && String(source.GARMENT_UPDATE_FEED_URL).trim();
  if (fromEnv) return normalizeFeedUrl(fromEnv);
  if (!configPath || !fs.existsSync(configPath)) return '';
  let data;
  try {
    data = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  } catch (error) {
    if (error instanceof SyntaxError) return '';
    throw error;
  }
  if (!data || typeof data !== 'object') return '';
  const keyed = platformFeedKey(platform);
  const platformUrl = keyed && data[keyed] != null ? String(data[keyed]).trim() : '';
  if (platformUrl) return normalizeFeedUrl(platformUrl);
  if (!data.feedUrl) return '';
  return normalizeFeedUrl(data.feedUrl);
}

module.exports = {
  normalizeFeedUrl,
  platformFeedKey,
  readFeedUrl,
};
