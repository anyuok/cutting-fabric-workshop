(function () {
  var TOKEN_KEY = 'jomall_bearer_token';
  var SESSION_KEY = 'jomall_session';
  var DEFAULT_BASE = 'http://8.148.10.32';

  function buildLoginBody(tenantName, account, password) {
    return {
      realm: 'tenant',
      tenantName: String(tenantName || '').trim(),
      account: String(account || '').trim(),
      password: password == null ? '' : String(password),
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
      return fetch(base + '/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: payload,
      }).then(function (response) {
        return readJson(response).then(function (parsed) {
          return { ok: response.ok, status: response.status, body: parsed };
        });
      }).catch(function () {
        return fetch('/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          credentials: 'include',
          body: payload,
        }).then(function (response) {
          return readJson(response).then(function (parsed) {
            return { ok: response.ok, status: response.status, body: parsed };
          });
        });
      });
    });
  }

  function saveSession(body, account, tenantName) {
    var user = body.user || {};
    sessionStorage.setItem(TOKEN_KEY, body.token);
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      userName: user.name || '',
      account: account,
      tenantId: user.tenantId || '',
      tenantName: user.tenantName || tenantName,
    }));
  }

  var api = {
    TOKEN_KEY: TOKEN_KEY,
    buildLoginBody: buildLoginBody,
    mapLoginError: mapLoginError,
    requestLogin: requestLogin,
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
      if (!payload.token) {
        showError({ title: '操作失败', message: '请稍后重试。' });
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
