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

function readFeedUrl(configPath, env) {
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
  if (!data || !data.feedUrl) return '';
  return normalizeFeedUrl(data.feedUrl);
}

module.exports = {
  normalizeFeedUrl,
  readFeedUrl,
};
