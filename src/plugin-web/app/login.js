(function () {
  var TOKEN_KEY = 'jomall_bearer_token';
  var SESSION_KEY = 'jomall_session';
  var DEFAULT_BASE = 'http://8.148.10.32';
  var PLUGIN_ID = 8800008003;
  var LOGIN_PATH = '/api/v1/auth/client/login';
  var VERIFY_PATH = '/api/v1/auth/client/verify';
  var MAX_TIMER_MS = 2147483647;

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

  function requestLogin(body) {
    if (typeof window !== 'undefined' && window.garmentDesktop && typeof window.garmentDesktop.login === 'function') {
      return window.garmentDesktop.login(body);
    }
    var payload = JSON.stringify(body);
    return resolveBaseUrl().then(function (base) {
      return fetch(base + LOGIN_PATH, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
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

  function pickAccessToken(body) {
    if (!body || typeof body !== 'object') return '';
    if (body.accessToken != null && String(body.accessToken).trim()) return String(body.accessToken).trim();
    if (body.token != null && String(body.token).trim()) return String(body.token).trim();
    return '';
  }

  function pickPermissionExpiresAt(body) {
    if (!body || typeof body !== 'object') return '';
    if (body.expiresAt != null && String(body.expiresAt).trim()) {
      return String(body.expiresAt).trim();
    }
    return '';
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

  function updateStoredExpiresAt(expiresAt) {
    var session = readStoredSession() || {};
    session.expiresAt = expiresAt || '';
    session.permissionExpiresAt = expiresAt || '';
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    } catch (ignore) { /* ignore */ }
  }

  function saveSession(body, account, tenantName) {
    var accessToken = pickAccessToken(body);
    var permissionExpiresAt = pickPermissionExpiresAt(body);
    sessionStorage.setItem(TOKEN_KEY, accessToken);
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      userName: body.userId || '',
      account: account,
      tenantId: body.tenantId != null ? body.tenantId : '',
      tenantName: tenantName,
      userId: body.userId || '',
      installId: body.installId != null ? body.installId : '',
      expiresAt: permissionExpiresAt,
      permissionExpiresAt: permissionExpiresAt,
    }));
  }

  function stopDesktopBatchBestEffort() {
    if (typeof window === 'undefined'
      || !window.garmentDesktop
      || !window.garmentDesktop.batch
      || typeof window.garmentDesktop.batch.stopAll !== 'function') {
      return Promise.resolve();
    }
    return Promise.resolve(window.garmentDesktop.batch.stopAll()).catch(function () { /* keep logout */ });
  }

  function logoutLocalAndRemote() {
    clearExpiryTimer();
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
  var verifyInFlight = null;

  function clearExpiryTimer() {
    if (expiryTimerId != null) {
      clearTimeout(expiryTimerId);
      expiryTimerId = null;
    }
  }

  function forcePermissionExpiredLogout(options) {
    var opts = options && typeof options === 'object' ? options : {};
    if (permissionExpiryHandling) {
      return Promise.resolve({ expired: true, handling: true });
    }
    permissionExpiryHandling = true;
    clearExpiryTimer();
    // Stop batch workers before the blocking alert, otherwise heavy PSD jobs keep
    // running under an expired session and the window becomes unresponsive.
    return stopDesktopBatchBestEffort().then(function () {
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

  function scheduleExpiryTimer(expiresAt) {
    clearExpiryTimer();
    var raw = String(expiresAt || '').trim();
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
        scheduleExpiryTimer(expiresAt);
        return;
      }
      forcePermissionExpiredLogout();
    }, wait);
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
      var expiresAt = pickPermissionExpiresAt(body);
      updateStoredExpiresAt(expiresAt);
      if (isPermissionExpired(expiresAt, opts.nowMs)) {
        return forcePermissionExpiredLogout(opts);
      }
      scheduleExpiryTimer(expiresAt);
      return { expired: false, expiresAt: expiresAt };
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
    pickPermissionExpiresAt: pickPermissionExpiresAt,
    isPermissionExpired: isPermissionExpired,
    clearLocalSession: clearLocalSession,
    enforcePermissionExpiry: enforcePermissionExpiry,
    startPermissionWatch: startPermissionWatch,
    scheduleExpiryTimer: scheduleExpiryTimer,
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

  var tenantInput = document.getElementById('tenantName');
  var accountInput = document.getElementById('account');
  var passwordInput = document.getElementById('password');
  var submitButton = document.getElementById('submit');
  var errorBox = document.getElementById('loginError');
  var errorTitle = document.getElementById('errorTitle');
  var errorMessage = document.getElementById('errorMessage');
  var submitting = false;

  function canSubmit() {
    return tenantInput.value.trim().length > 0 && accountInput.value.trim().length > 0 && passwordInput.value.length > 0;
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

  tenantInput.addEventListener('input', refreshButton);
  accountInput.addEventListener('input', refreshButton);
  passwordInput.addEventListener('input', refreshButton);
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

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    if (!canSubmit() || submitting) return;
    var body = buildLoginBody(tenantInput.value, accountInput.value, passwordInput.value);
    submitting = true;
    errorBox.hidden = true;
    refreshButton();
    requestLogin(body).then(function (result) {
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
      saveSession(payload, body.account, body.tenantName);
      location.assign('/');
    }).catch(function () {
      showError({ title: '操作失败', message: '请稍后重试。' });
    }).then(function () {
      submitting = false;
      refreshButton();
    });
  });
})();
