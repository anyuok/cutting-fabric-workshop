'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { buildLoginPayload } = require('./auth-login');

function savedLogins(directory, base, storage) {
  const key = createHash('sha256').update(base).digest('hex');
  const file = path.join(directory, 'saved-logins-' + key + '.bin');

  function read() {
    if (!storage.isEncryptionAvailable()) throw new Error('加密不可用');
    let bytes;
    try {
      bytes = fs.readFileSync(file);
    } catch (error) {
      if (error.code === 'ENOENT') return { entries: [], lastId: null };
      throw error;
    }
    const data = JSON.parse(storage.decryptString(bytes));
    if (data.base !== base || !Array.isArray(data.entries)) throw new Error('记录不可用');
    return data;
  }

  function write(data) {
    const bytes = storage.encryptString(JSON.stringify({ ...data, base }));
    fs.writeFileSync(file + '.tmp', bytes, { mode: 0o600 });
    fs.renameSync(file + '.tmp', file);
  }

  function list() {
    const { entries, lastId } = read();
    return {
      entries: entries.map(({ id, tenantName, account, password }) => ({
        id, tenantName, account, hasPassword: Boolean(password),
      })),
      lastId,
    };
  }

  function forget(id) {
    const data = read();
    data.entries = data.entries.filter(entry => entry.id !== id);
    if (data.lastId === id) data.lastId = null;
    write(data);
    return list();
  }

  function fill(body, id) {
    const entry = read().entries.find(item => item.id === id
      && item.tenantName === body.tenantName && item.account === body.account);
    if (!entry?.password) throw new Error('请重新输入密码');
    return { ...body, password: entry.password };
  }

  function update(body, remember, result) {
    const payload = result?.body;
    if (!result?.ok || ![payload?.accessToken, payload?.token].some(t => typeof t === 'string' && t.trim())) return;
    const end = String(payload.sessionExpiresAt || '').trim() || payload.expiresAt;
    if (end && Date.parse(end) <= Date.now()) return;
    const valid = buildLoginPayload(body).body;
    if (!valid) return;
    const { tenantName, account, password } = valid;
    const data = read();
    const entries = data.entries.filter(item => item.tenantName !== tenantName || item.account !== account);
    const lastId = randomUUID();
    const entry = { id: lastId, tenantName, account };
    if (remember) entry.password = password;
    entries.unshift(entry);
    write({ entries, lastId });
  }

  return { list, forget, fill, update };
}

module.exports = { savedLogins };
