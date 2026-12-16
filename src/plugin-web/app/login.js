(function () {
  var TOKEN_KEY = 'jomall_bearer_token';
  var SESSION_KEY = 'jomall_session';
  var DEFAULT_BASE = 'http://8.148.10.32';
  var PLUGIN_ID = 'cutting-fabric-workshop';
  var LOGIN_PATH = '/api/v1/auth/client/login';
  var VERIFY_PATH = '/api/v1/auth/client/verify';
  var REFRESH_PATH = '/api/v1/auth/client/refresh';
  var REFRESH_BEFORE_MS = 30 * 1000;
  var MAX_TIMER_MS = 2147483647;

  function newIdempotencyKey() {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID();
    }
    return 'idem-' + Date.now() + '-' + Math.random().toString(16).slice(2);
  }

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  /** API returns UTC (Z); store/display as Beijing (+08:00). */
  function toBeijingIso(value) {
    var raw = String(value || '').trim();
    if (!raw) return '';
    var ms = Date.parse(raw);
    if (!Number.isFinite(ms)) return '';
    var bj = new Date(ms + 8 * 60 * 60 * 1000);
    return bj.getUTCFullYear() + '-' + pad2(bj.getUTCMonth() + 1) + '-' + pad2(bj.getUTCDate())
      + 'T' + pad2(bj.getUTCHours()) + ':' + pad2(bj.getUTCMinutes()) + ':' + pad2(bj.getUTCSeconds())
      + '.' + String(bj.getUTCMilliseconds()).padStart(3, '0') + '+08:00';
  }

  function resolveDeviceType() {
    try {
      if (typeof navigator !== 'undefined' && /Mac|iPhone|iPad|iPod/i.test(navigator.userAgent || '')) {
        return 'macos';
      }
    } catch (ignore) { /* fall through */ }
    return 'windows';
  }

  function buildLoginBody(tenantName, account, password) {
    return {
      pluginId: PLUGIN_ID,
      tenantName: String(tenantName || '').trim(),
      account: String(account || '').trim(),
      password: password == null ? '' : String(password),
      deviceType: resolveDeviceType(),
    };
  }

  function mapLoginError(error) {
    var status = error && error.status;
    var code = error && error.code;
    var message = error && error.message;
    if (status === 401 || code === 'SESSION_EXPIRED') {
      return { title: '需要重新授权', message: '平台会话已失效，请重新登录。' };
    }
    if (status === 428 || code === 'ERP_REAUTH_REQUIRED') {
      return { title: '需要补充 ERP 授权', message: message || '当前 ERP 凭证不可用，请完成补充授权后继续。' };
    }
    if (status === 403 || (code && String(code).slice(-17) === 'PERMISSION_DENIED')) {
      return { title: '暂无操作权限', message: message || '请联系管理员确认 ERP 权限。' };
    }
    if (status === 429 || code === 'RATE_LIMITED') {
      return { title: '请求较多', message: '请稍后再试。' };
    }
    if (status === 503 || code === 'UPSTREAM_UNAVAILABLE') {
      return { title: '服务暂不可用', message: '上游服务暂时不可用，请稍后重试。' };
    }
    return { title: '操作失败', message: message || '请稍后重试。' };
  }

  function readJson(response) {
    return response.json().catch(function () { return {}; });
  }

  function resolveBaseUrl() {
    return fetch('/app/auth-config.json', { cache: 'no-store' }).then(function (response) {
      if (!response.ok) return DEFAULT_BASE;
      return response.json().then(function (data) {
        var base = data && data.baseUrl ? String(data.baseUrl).trim().replace(/\/$/, '') : '';
        return base || DEFAULT_BASE;
      }).catch(function () { return DEFAULT_BASE; });
    }).catch(function () { return DEFAULT_BASE; });
  }

  function requestLogin(body, options) {
    if (typeof window !== 'undefined' && window.garmentDesktop && typeof window.garmentDesktop.login === 'function') {
      return window.garmentDesktop.login(body, options);
    }
    return resolveBaseUrl().then(async function (base) {
      if (options && browserStore) {
        if (base !== browserStore.base) {
          return { ok: false, status: 400, body: { message: '认证服务已变化，请刷新页面。' } };
        }
        if (options.savedId) {
          try {
            body.password = await browserStore.password(options.savedId, body);
          } catch {
            return { ok: false, status: 400, body: { message: '账号记录不可用，请刷新页面或重新输入密码。' } };
          }
        }
      }
      return fetch(base + LOGIN_PATH, {
        method: 'POST',
        redirect: 'error',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(body),
      }).then(function (response) {
        return readJson(response).then(function (parsed) {
          return { ok: response.ok, status: response.status, body: parsed };
        });
      });
    }).catch(function () {
      return { ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } };
    });
  }

  function readAccessToken() {
    try {
      return String(sessionStorage.getItem(TOKEN_KEY) || '').trim();
    } catch (ignore) {
      return '';
    }
  }

  function requestVerify() {
    if (typeof window !== 'undefined' && window.garmentDesktop && typeof window.garmentDesktop.verify === 'function') {
      return window.garmentDesktop.verify();
    }
    var accessToken = readAccessToken();
    if (!accessToken) {
      return Promise.resolve({
        ok: false,
        status: 401,
        body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' },
      });
    }
    var payload = JSON.stringify({ pluginId: PLUGIN_ID });
    return resolveBaseUrl().then(function (base) {
      return fetch(base + VERIFY_PATH, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          Authorization: 'Bearer ' + accessToken,
        },
        body: payload,
      }).then(function (response) {
        return readJson(response).then(function (parsed) {
          return { ok: response.ok, status: response.status, body: parsed };
        });
      });
    }).catch(function () {
      return { ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } };
    });
  }

  function readRefreshToken() {
    var session = readStoredSession();
    return session && session.refreshToken ? String(session.refreshToken).trim() : '';
  }

  function requestRefresh() {
    if (typeof window !== 'undefined' && window.garmentDesktop && typeof window.garmentDesktop.refresh === 'function') {
      return window.garmentDesktop.refresh();
    }
    var refreshToken = readRefreshToken();
    if (!refreshToken) {
      return Promise.resolve({
        ok: false,
        status: 401,
        body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' },
      });
    }
    var payload = JSON.stringify({ pluginId: PLUGIN_ID, refreshToken: refreshToken });
    var idempotencyKey = newIdempotencyKey();
    return resolveBaseUrl().then(function (base) {
      return fetch(base + REFRESH_PATH, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          'Idempotency-Key': idempotencyKey,
        },
        body: payload,
      }).then(function (response) {
        return readJson(response).then(function (parsed) {
          return { ok: response.ok, status: response.status, body: parsed };
        });
      });
    }).catch(function () {
      return { ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } };
    });
  }

  function pickAccessToken(body) {
    if (!body || typeof body !== 'object') return '';
    if (body.accessToken != null && String(body.accessToken).trim()) return String(body.accessToken).trim();
    if (body.token != null && String(body.token).trim()) return String(body.token).trim();
    return '';
  }

  function pickAccessExpiresAt(body) {
    if (!body || typeof body !== 'object') return '';
    if (body.expiresAt != null && String(body.expiresAt).trim()) {
      return toBeijingIso(body.expiresAt) || String(body.expiresAt).trim();
    }
    return '';
  }

  function pickSessionExpiresAt(body) {
    if (!body || typeof body !== 'object') return '';
    if (body.sessionExpiresAt != null && String(body.sessionExpiresAt).trim()) {
      return toBeijingIso(body.sessionExpiresAt) || String(body.sessionExpiresAt).trim();
    }
    return '';
  }

  // Absolute permission/session deadline: prefer sessionExpiresAt, else expiresAt.
  function pickPermissionExpiresAt(body) {
    return pickSessionExpiresAt(body) || pickAccessExpiresAt(body);
  }

  function isPermissionExpired(expiresAt, nowMs) {
    var raw = String(expiresAt || '').trim();
    if (!raw) return false;
    var end = Date.parse(raw);
    if (!Number.isFinite(end)) return false;
    var now = nowMs == null ? Date.now() : nowMs;
    return now > end;
  }

  function readStoredSession() {
    try {
      var raw = sessionStorage.getItem(SESSION_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      return parsed && typeof parsed === 'object' ? parsed : null;
    } catch (ignore) {
      return null;
    }
  }

  function clearLocalSession() {
    try {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(SESSION_KEY);
    } catch (ignore) { /* ignore */ }
  }

  function updateStoredTokens(body) {
    var session = readStoredSession() || {};
    var accessToken = pickAccessToken(body);
    var expiresAt = pickAccessExpiresAt(body);
    var sessionExpiresAt = pickSessionExpiresAt(body) || session.sessionExpiresAt || '';
    if (accessToken) {
      try { sessionStorage.setItem(TOKEN_KEY, accessToken); } catch (ignore) { /* ignore */ }
    }
    if (body && body.refreshToken != null && String(body.refreshToken).trim()) {
      session.refreshToken = String(body.refreshToken).trim();
    }
    if (expiresAt) session.expiresAt = expiresAt;
    if (sessionExpiresAt) {
      session.sessionExpiresAt = sessionExpiresAt;
      session.permissionExpiresAt = sessionExpiresAt;
    } else if (expiresAt && !session.permissionExpiresAt) {
      session.permissionExpiresAt = expiresAt;
    }
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    } catch (ignore) { /* ignore */ }
    return { expiresAt: expiresAt, sessionExpiresAt: sessionExpiresAt || session.permissionExpiresAt || '' };
  }

  function saveSession(body, account, tenantName) {
    var accessToken = pickAccessToken(body);
    var expiresAt = pickAccessExpiresAt(body);
    var sessionExpiresAt = pickSessionExpiresAt(body);
    var permissionExpiresAt = sessionExpiresAt || expiresAt;
    var refreshToken = body.refreshToken != null ? String(body.refreshToken).trim() : '';
    sessionStorage.setItem(TOKEN_KEY, accessToken);
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      userName: body.userId || '',
      account: account,
      tenantId: body.tenantId != null ? body.tenantId : '',
      tenantName: tenantName,
      userId: body.userId || '',
      installId: body.installId != null ? body.installId : '',
      refreshToken: refreshToken,
      expiresAt: expiresAt,
      sessionExpiresAt: sessionExpiresAt,
      permissionExpiresAt: permissionExpiresAt,
      loggedInAt: Date.now(),
    }));
  }

  function pauseDesktopBatchBestEffort() {
    if (typeof window === 'undefined'
      || !window.garmentDesktop
      || !window.garmentDesktop.batch
      || typeof window.garmentDesktop.batch.pauseAll !== 'function') {
      return Promise.resolve();
    }
    return Promise.resolve(window.garmentDesktop.batch.pauseAll()).catch(function () { /* keep logout */ });
  }

  function resolveBatchAfterLogin(payload, account, tenantName) {
    if (typeof window === 'undefined'
      || !window.garmentDesktop
      || !window.garmentDesktop.batch
      || typeof window.garmentDesktop.batch.resolveAfterLogin !== 'function') {
      return Promise.resolve({ resumeAvailable: false, cleared: false });
    }
    var identity = {
      tenantId: payload && payload.tenantId != null ? payload.tenantId : '',
      userId: payload && payload.userId != null ? payload.userId : '',
      account: account,
      tenantName: tenantName,
    };
    return Promise.resolve(window.garmentDesktop.batch.resolveAfterLogin(identity)).then(function (decision) {
      var result = decision && typeof decision === 'object' ? decision : { resumeAvailable: false, cleared: false };
      if (!result.resumeAvailable) return result;
      var cont = typeof window.confirm === 'function'
        ? window.confirm('检测到未完成的 PSD 批量裁片任务（登录失效时已暂停）。是否继续处理？\n\n选「取消」将清除未完成任务。')
        : true;
      if (cont && typeof window.garmentDesktop.batch.resumeAll === 'function') {
        return Promise.resolve(window.garmentDesktop.batch.resumeAll()).then(function () {
          return { resumeAvailable: true, cleared: false, resumed: true };
        });
      }
      if (typeof window.garmentDesktop.batch.discardUnfinished === 'function') {
        return Promise.resolve(window.garmentDesktop.batch.discardUnfinished()).then(function () {
          return { resumeAvailable: true, cleared: true, resumed: false };
        });
      }
      return result;
    }).catch(function () {
      return { resumeAvailable: false, cleared: false, failed: true };
    });
  }

  function logoutLocalAndRemote() {
    clearExpiryTimer();
    clearRefreshTimer();
    clearLocalSession();
    var desktopLogout = typeof window !== 'undefined'
      && window.garmentDesktop
      && typeof window.garmentDesktop.logout === 'function'
      ? window.garmentDesktop.logout()
      : Promise.resolve();
    return Promise.resolve(desktopLogout).catch(function () { /* still leave local session */ });
  }

  var permissionExpiryHandling = false;
  var expiryTimerId = null;
  var refreshTimerId = null;
  var verifyInFlight = null;
  var refreshInFlight = null;

  function clearExpiryTimer() {
    if (expiryTimerId != null) {
      clearTimeout(expiryTimerId);
      expiryTimerId = null;
    }
  }

  function clearRefreshTimer() {
    if (refreshTimerId != null) {
      clearTimeout(refreshTimerId);
      refreshTimerId = null;
    }
  }

  function forcePermissionExpiredLogout(options) {
    var opts = options && typeof options === 'object' ? options : {};
    if (permissionExpiryHandling) {
      return Promise.resolve({ expired: true, handling: true });
    }
    permissionExpiryHandling = true;
    clearExpiryTimer();
    // Pause (kill in-flight worker) before the blocking alert so the window stays
    // responsive; unfinished files stay queued for same-account resume.
    return pauseDesktopBatchBestEffort().then(function () {
      if (typeof window !== 'undefined' && typeof window.alert === 'function') {
        window.alert('权限已过期，请重新登录或联系管理员续期。');
      }
    }).then(function () {
      return logoutLocalAndRemote();
    }).then(function () {
      if (opts.redirect !== false && typeof location !== 'undefined') {
        location.replace('/app/login.html');
      }
      return { expired: true };
    }).catch(function () {
      permissionExpiryHandling = false;
      return { expired: true, failed: true };
    });
  }

  function scheduleExpiryTimer(sessionExpiresAt) {
    clearExpiryTimer();
    var raw = String(sessionExpiresAt || '').trim();
    if (!raw) return;
    var end = Date.parse(raw);
    if (!Number.isFinite(end)) return;
    var delay = end - Date.now();
    if (delay <= 0) {
      forcePermissionExpiredLogout();
      return;
    }
    var wait = delay > MAX_TIMER_MS ? MAX_TIMER_MS : delay;
    expiryTimerId = setTimeout(function () {
      expiryTimerId = null;
      if (delay > MAX_TIMER_MS) {
        scheduleExpiryTimer(sessionExpiresAt);
        return;
      }
      forcePermissionExpiredLogout();
    }, wait);
  }

  function scheduleRefreshTimer(expiresAt) {
    // Desktop main process owns refresh timing; renderer only schedules for browser path.
    if (typeof window !== 'undefined' && window.garmentDesktop && typeof window.garmentDesktop.refresh === 'function') {
      return;
    }
    clearRefreshTimer();
    var raw = String(expiresAt || '').trim();
    if (!raw) return;
    var end = Date.parse(raw);
    if (!Number.isFinite(end)) return;
    var delay = end - Date.now() - REFRESH_BEFORE_MS;
    if (delay <= 0) {
      runTokenRefresh();
      return;
    }
    var wait = delay > MAX_TIMER_MS ? MAX_TIMER_MS : delay;
    refreshTimerId = setTimeout(function () {
      refreshTimerId = null;
      if (delay > MAX_TIMER_MS) {
        scheduleRefreshTimer(expiresAt);
        return;
      }
      runTokenRefresh();
    }, wait);
  }

  function runTokenRefresh() {
    if (refreshInFlight) return refreshInFlight;
    refreshInFlight = requestRefresh().then(function (result) {
      var body = result && result.body || {};
      if (!result || !result.ok) {
        var status = result && result.status;
        if (status === 401 || status === 403) {
          return forcePermissionExpiredLogout();
        }
        return { ok: false, status: status || 0 };
      }
      var stored = updateStoredTokens(body);
      scheduleRefreshTimer(stored.expiresAt);
      if (stored.sessionExpiresAt) scheduleExpiryTimer(stored.sessionExpiresAt);
      return { ok: true, expiresAt: stored.expiresAt };
    }).catch(function () {
      return { ok: false };
    }).then(function (outcome) {
      refreshInFlight = null;
      return outcome;
    });
    return refreshInFlight;
  }

  function enforcePermissionExpiry(options) {
    var opts = options && typeof options === 'object' ? options : {};
    if (permissionExpiryHandling) {
      return Promise.resolve({ expired: true, handling: true });
    }
    if (verifyInFlight) return verifyInFlight;

    verifyInFlight = requestVerify().then(function (result) {
      var body = result && result.body || {};
      if (!result || !result.ok) {
        var status = result && result.status;
        if (status === 401 || status === 403) {
          return forcePermissionExpiredLogout(opts);
        }
        // Network / upstream blip: keep session, rely on focus retry.
        return { expired: false, verifyFailed: true, status: status || 0 };
      }
      var accessExpiresAt = pickAccessExpiresAt(body);
      var session = readStoredSession() || {};
      var sessionExpiresAt = session.sessionExpiresAt || session.permissionExpiresAt || '';
      updateStoredTokens({
        expiresAt: accessExpiresAt,
        sessionExpiresAt: sessionExpiresAt,
        accessToken: readAccessToken(),
        refreshToken: session.refreshToken,
      });
      if (sessionExpiresAt && isPermissionExpired(sessionExpiresAt, opts.nowMs)) {
        return forcePermissionExpiredLogout(opts);
      }
      if (accessExpiresAt && isPermissionExpired(accessExpiresAt, opts.nowMs)) {
        return runTokenRefresh().then(function (refreshed) {
          if (refreshed && refreshed.ok) return { expired: false, refreshed: true };
          return forcePermissionExpiredLogout(opts);
        });
      }
      scheduleRefreshTimer(accessExpiresAt);
      if (sessionExpiresAt) scheduleExpiryTimer(sessionExpiresAt);
      return { expired: false, expiresAt: accessExpiresAt, sessionExpiresAt: sessionExpiresAt };
    }).catch(function () {
      return { expired: false, verifyFailed: true };
    }).then(function (outcome) {
      verifyInFlight = null;
      return outcome;
    });

    return verifyInFlight;
  }

  function startPermissionWatch() {
    var startedAt = Date.now();
    var lastVerifyAt = 0;
    var hiddenSince = null;
    // Ignore focus churn right after load; only re-check after a real background stay.
    var SETTLE_MS = 3000;
    var RESUME_HIDDEN_MS = 60 * 1000;
    var RESUME_COOLDOWN_MS = 5 * 60 * 1000;

    function runVerify() {
      lastVerifyAt = Date.now();
      // Background call: never toggle workbench busy/loading for verify.
      return enforcePermissionExpiry();
    }

    if (typeof window !== 'undefined'
      && window.garmentDesktop
      && typeof window.garmentDesktop.onTokensUpdated === 'function') {
      window.garmentDesktop.onTokensUpdated(function (payload) {
        var stored = updateStoredTokens(payload || {});
        if (stored.sessionExpiresAt) scheduleExpiryTimer(stored.sessionExpiresAt);
      });
    }

    var session = readStoredSession();
    if (session && session.expiresAt) scheduleRefreshTimer(session.expiresAt);
    if (session && (session.sessionExpiresAt || session.permissionExpiresAt)) {
      scheduleExpiryTimer(session.sessionExpiresAt || session.permissionExpiresAt);
    }

    runVerify();

    if (typeof document === 'undefined') return;
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') {
        hiddenSince = Date.now();
        return;
      }
      if (document.visibilityState !== 'visible') return;
      if (Date.now() - startedAt < SETTLE_MS) return;
      if (hiddenSince == null) return;
      var hiddenFor = Date.now() - hiddenSince;
      hiddenSince = null;
      if (hiddenFor < RESUME_HIDDEN_MS) return;
      if (Date.now() - lastVerifyAt < RESUME_COOLDOWN_MS) return;
      runVerify();
    });
  }

  var api = {
    TOKEN_KEY: TOKEN_KEY,
    SESSION_KEY: SESSION_KEY,
    PLUGIN_ID: PLUGIN_ID,
    buildLoginBody: buildLoginBody,
    mapLoginError: mapLoginError,
    requestLogin: requestLogin,
    requestVerify: requestVerify,
    requestRefresh: requestRefresh,
    toBeijingIso: toBeijingIso,
    pickPermissionExpiresAt: pickPermissionExpiresAt,
    pickAccessExpiresAt: pickAccessExpiresAt,
    isPermissionExpired: isPermissionExpired,
    clearLocalSession: clearLocalSession,
    enforcePermissionExpiry: enforcePermissionExpiry,
    startPermissionWatch: startPermissionWatch,
    scheduleExpiryTimer: scheduleExpiryTimer,
    scheduleRefreshTimer: scheduleRefreshTimer,
  };

  if (typeof module === 'object' && module.exports) module.exports = api;
  if (typeof window !== 'undefined') window.GarmentLogin = api;
  if (typeof document === 'undefined') return;

  var form = document.getElementById('loginForm');
  if (!form) return;
  try {
    if (sessionStorage.getItem(TOKEN_KEY)) {
      location.replace('/');
      return;
    }
  } catch (ignore) { /* keep the form visible */ }

  async function openBrowserStore() {
    if (!window.isSecureContext || !crypto.subtle || !navigator.locks || window.top !== window) {
      throw new Error('浏览器加密不可用');
    }
    const base = await resolveBaseUrl();
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open('jomall-workshop-logins', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('vaults');
      request.onerror = request.onblocked = () => reject(new Error('无法打开账号记录'));
      request.onsuccess = () => resolve(request.result);
    });
    db.onversionchange = () => db.close();
    const encoder = new TextEncoder();
    const additionalData = encoder.encode(base);

    function transaction(record) {
      return new Promise((resolve, reject) => {
        const tx = db.transaction('vaults', record ? 'readwrite' : 'readonly');
        const store = tx.objectStore('vaults');
        const request = record ? store.put(record, base) : store.get(base);
        tx.oncomplete = () => resolve(request.result);
        tx.onabort = () => reject(tx.error);
      });
    }

    async function read(record) {
      if (!record) return { entries: [], lastId: null };
      const bytes = await crypto.subtle.decrypt(
        { name: 'AES-GCM', iv: record.iv, additionalData }, record.key, record.ciphertext);
      return JSON.parse(new TextDecoder().decode(bytes));
    }

    function list(data) {
      return {
        entries: data.entries.map(({ id, account, tenantName, password }) => ({
          id, account, tenantName, hasPassword: Boolean(password),
        })),
        lastId: data.lastId,
      };
    }

    function change(edit) {
      return navigator.locks.request('jomall-workshop-logins', async () => {
        const record = await transaction();
        const data = await read(record);
        edit(data);
        const key = record ? record.key : await crypto.subtle.generateKey(
          { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const ciphertext = await crypto.subtle.encrypt(
          { name: 'AES-GCM', iv, additionalData }, key, encoder.encode(JSON.stringify(data)));
        await transaction({ key, iv, ciphertext });
        return list(data);
      });
    }

    function matches(item, body) {
      return item.tenantName === body.tenantName && item.account === body.account;
    }

    return {
      base,
      async savedLogins() { return list(await read(await transaction())); },
      async password(id, body) {
        const data = await read(await transaction());
        const entry = data.entries.find(item => item.id === id && matches(item, body));
        if (!entry || !entry.password) throw new Error('保存记录已更改');
        return entry.password;
      },
      forgetLogin(id) {
        return change(data => {
          data.entries = data.entries.filter(item => item.id !== id);
          if (data.lastId === id) data.lastId = null;
        });
      },
      update(body, options) {
        return change(data => {
          const previous = data.entries.find(item => matches(item, body));
          if (options.savedId && (!previous || previous.id !== options.savedId || previous.password !== body.password)) return;
          data.entries = data.entries.filter(item => !matches(item, body));
          data.lastId = previous ? previous.id : crypto.randomUUID();
          const entry = { id: data.lastId, tenantName: body.tenantName, account: body.account };
          if (options.remember) entry.password = body.password;
          data.entries.unshift(entry);
        });
      },
    };
  }

  var tenantInput = document.getElementById('tenantName');
  var accountInput = document.getElementById('account');
  var passwordInput = document.getElementById('password');
  var submitButton = document.getElementById('submit');
  var errorBox = document.getElementById('loginError');
  var errorTitle = document.getElementById('errorTitle');
  var errorMessage = document.getElementById('errorMessage');
  var submitting = false;
  var desktop = window.garmentDesktop;
  var browserStore = null;
  var loginStore = desktop;
  var remember = document.getElementById('remember');
  var rememberRow = document.getElementById('rememberRow');
  var accounts = document.getElementById('accounts');
  var menu = document.getElementById('savedAccounts');
  var arrow = document.getElementById('showAccounts');
  var savedId = null;
  var historyEntries = [];
  var selectedEntry = null;
  var manualRemember = null;
  var removing = false;
  var loadingAccounts = !desktop || Boolean(desktop.savedLogins);

  function canSubmit() {
    return !loadingAccounts && !removing && tenantInput.value.trim().length > 0 && accountInput.value.trim().length > 0
      && (savedId !== null || passwordInput.value.length > 0);
  }

  function refreshButton() {
    submitButton.disabled = submitting || !canSubmit();
    submitButton.textContent = submitting ? '正在登录…' : '登录';
  }

  function showError(state) {
    errorTitle.textContent = state.title;
    errorMessage.textContent = state.message;
    errorBox.hidden = false;
  }

  function setSaved(id) {
    savedId = id;
    passwordInput.required = !id;
    passwordInput.placeholder = id ? '••••••••' : '登录密码';
    togglePassword.hidden = Boolean(id);
    refreshButton();
  }

  remember.addEventListener('change', function () {
    manualRemember = remember.checked;
  });

  function editIdentity() {
    var match = historyEntries.find(function (item) {
      return item.tenantName === tenantInput.value.trim() && item.account === accountInput.value.trim();
    });
    if (selectedEntry !== match) {
      selectedEntry = match;
      remember.checked = manualRemember !== false && (!match || match.hasPassword);
    }
    setSaved(null);
  }
  tenantInput.addEventListener('input', editIdentity);
  accountInput.addEventListener('input', editIdentity);
  passwordInput.addEventListener('input', function () { setSaved(null); });
  passwordInput.addEventListener('keydown', function (event) {
    if (savedId && ['Backspace', 'Delete'].includes(event.key)) setSaved(null);
  });
  refreshButton();

  var togglePassword = document.getElementById('togglePassword');
  if (togglePassword) {
    togglePassword.addEventListener('click', function () {
      var visible = passwordInput.type === 'text';
      passwordInput.type = visible ? 'password' : 'text';
      togglePassword.setAttribute('aria-pressed', visible ? 'false' : 'true');
      togglePassword.setAttribute('aria-label', visible ? '显示密码' : '隐藏密码');
      togglePassword.querySelector('.eye-open').hidden = !visible;
      togglePassword.querySelector('.eye-off').hidden = visible;
    });
  }

  function openMenu(open) {
    menu.hidden = !open;
    arrow.setAttribute('aria-expanded', String(open));
  }

  function selectEntry(entry) {
    if (submitting || removing) return;
    tenantInput.value = entry.tenantName;
    accountInput.value = entry.account;
    passwordInput.value = '';
    if (passwordInput.type === 'text') togglePassword.click();
    errorBox.hidden = true;
    if (!selectedEntry || selectedEntry.id !== entry.id) {
      selectedEntry = entry;
      manualRemember = null;
      remember.checked = entry.hasPassword;
    }
    setSaved(entry.hasPassword ? entry.id : null);
    openMenu(false);
  }

  async function forget(entry) {
    if (submitting || removing) return;
    removing = true;
    refreshButton();
    try {
      var data = await loginStore.forgetLogin(entry.id);
      if (!data) throw new Error();
      if (selectedEntry && selectedEntry.id === entry.id) {
        tenantInput.value = accountInput.value = passwordInput.value = '';
        selectedEntry = null;
        manualRemember = null;
        remember.checked = true;
        setSaved(null);
      }
      renderAccounts(data);
    } catch {
      showError({ title: '删除失败', message: '本机记录未能删除，请重试。' });
    } finally {
      removing = false;
      openMenu(false);
      refreshButton();
    }
  }

  function renderAccounts(data) {
    historyEntries = data.entries;
    menu.replaceChildren();
    arrow.hidden = !data.entries.length;
    data.entries.forEach(function (entry) {
      var row = document.createElement('div');
      var choose = document.createElement('button');
      var remove = document.createElement('button');
      choose.type = remove.type = 'button';
      choose.title = entry.account + ' · ' + entry.tenantName;
      choose.appendChild(document.createElement('strong')).textContent = entry.account;
      choose.appendChild(document.createElement('small')).textContent = entry.tenantName
        + (entry.hasPassword ? '' : ' · 未记住密码');
      choose.onclick = function () { selectEntry(entry); };
      remove.textContent = '×';
      remove.title = '删除已记住的账号 ' + choose.title;
      remove.setAttribute('aria-label', remove.title);
      remove.onclick = function () { forget(entry); };
      row.append(choose, remove);
      menu.append(row);
    });
  }

  if (!desktop || desktop.savedLogins) {
    arrow.onclick = function () { openMenu(menu.hidden); };
    accounts.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !menu.hidden) { openMenu(false); arrow.focus(); }
      if (event.key === 'ArrowDown' && event.target === accountInput && !arrow.hidden) {
        event.preventDefault();
        openMenu(true);
        menu.querySelector('button').focus();
      }
    });
    document.addEventListener('click', function (event) {
      if (!accounts.contains(event.target)) openMenu(false);
    });
    accounts.addEventListener('focusout', function (event) {
      if (event.relatedTarget && !accounts.contains(event.relatedTarget)) openMenu(false);
    });
    async function loadAccounts() {
      if (!desktop) {
        browserStore = await openBrowserStore();
        loginStore = browserStore;
      }
      var data = await loginStore.savedLogins();
      if (!data) throw new Error();
      if (!loadingAccounts) return;
      renderAccounts(data);
      rememberRow.hidden = false;
      var last = data.entries.find(function (item) { return item.id === data.lastId; });
      if (last && !tenantInput.value && !accountInput.value && !passwordInput.value) {
        selectEntry(last);
      } else {
        editIdentity();
      }
    }
    var loadTimeout;
    var deadline = new Promise(function (_, reject) {
      loadTimeout = setTimeout(function () { reject(new Error('读取超时')); }, 5000);
    });
    Promise.race([loadAccounts(), deadline]).catch(function () {
      showError({ title: '记住密码不可用', message: '无法读取本机加密记录，请手动登录。' });
    }).finally(function () {
      clearTimeout(loadTimeout);
      loadingAccounts = false;
      refreshButton();
    });
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    if (!canSubmit() || submitting) return;
    var body = buildLoginBody(tenantInput.value, accountInput.value, passwordInput.value);
    var options = rememberRow.hidden ? undefined : { savedId: savedId, remember: remember.checked };
    openMenu(false);
    submitting = true;
    [tenantInput, accountInput, passwordInput, remember, arrow].forEach(function (el) { el.disabled = true; });
    errorBox.hidden = true;
    refreshButton();
    requestLogin(body, options).then(async function (result) {
      var payload = result && result.body || {};
      if (!result || !result.ok) {
        showError(mapLoginError({ status: result && result.status, code: payload.code, message: payload.message }));
        return;
      }
      if (!pickAccessToken(payload)) {
        showError({ title: '操作失败', message: '请稍后重试。' });
        return;
      }
      if (isPermissionExpired(pickPermissionExpiresAt(payload))) {
        showError({ title: '权限已过期', message: '当前账号权限已过期，请联系管理员续期后再登录。' });
        return;
      }
      if (browserStore && options) {
        try {
          await browserStore.update(body, options);
        } catch {
          window.alert('无法更新浏览器中的账号记录，原有密码可能仍保留。');
        }
      }
      saveSession(payload, body.account, body.tenantName);
      if (typeof window !== 'undefined'
        && window.garmentDesktop
        && typeof window.garmentDesktop.refresh !== 'function'
        && pickAccessExpiresAt(payload)) {
        scheduleRefreshTimer(pickAccessExpiresAt(payload));
      }
      return resolveBatchAfterLogin(payload, body.account, body.tenantName).then(function () {
        location.assign('/');
      });
    }).catch(function () {
      showError({ title: '操作失败', message: '请稍后重试。' });
    }).then(function () {
      submitting = false;
      [tenantInput, accountInput, passwordInput, remember, arrow].forEach(function (el) { el.disabled = false; });
      refreshButton();
    });
  });
})();
