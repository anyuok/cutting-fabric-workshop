"""Forward tenant login to a configurable auth host. Never log credentials."""
from __future__ import annotations

import json
import os
import sys
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_AUTH_BASE = 'https://app.jomalls.com'
PLUGIN_ID = 'cutting-fabric-workshop'
LOGIN_PATH = '/api/v1/auth/client/login'
MAX_FIELD = 200
ALLOWED_DEVICE_TYPES = frozenset({'macos', 'windows'})


class AuthUpstreamError(Exception):
    pass


class LoginRejected(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def normalize_auth_base(value):
    text = str(value or '').strip().rstrip('/')
    parts = urlsplit(text)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise AuthUpstreamError('授权服务地址必须是 http 或 https')
    if parts.username or parts.password or parts.query or parts.fragment or parts.path not in ('', '/'):
        raise AuthUpstreamError('授权服务地址只保留协议和主机')
    port = f':{parts.port}' if parts.port else ''
    return f'{parts.scheme}://{parts.hostname}{port}'


def resolve_auth_base(environ=None, candidates=()):
    env = os.environ if environ is None else environ
    raw = (env.get('GARMENT_AUTH_BASE_URL') or '').strip()
    if raw:
        return normalize_auth_base(raw)
    for candidate in candidates:
        path = Path(candidate)
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and str(data.get('baseUrl') or '').strip():
            return normalize_auth_base(data['baseUrl'])
    return DEFAULT_AUTH_BASE


def auth_config_candidates(web_root):
    paths = []
    if getattr(sys, 'frozen', False):
        exe_dir = Path(sys.executable).resolve().parent
        paths.extend((exe_dir / 'auth-config.json', exe_dir.parent / 'auth-config.json'))
    paths.append(Path(web_root) / 'auth-config.json')
    return paths


def resolve_device_type(value):
    text = str(value or '').strip().lower()
    if text in ALLOWED_DEVICE_TYPES:
        return text
    return 'windows'


def login_payload(data):
    if not isinstance(data, dict):
        raise LoginRejected(400, 'VALIDATION_FAILED', '登录请求无效')
    tenant = str(data.get('tenantName') or '').strip()
    account = str(data.get('account') or '').strip()
    password = '' if data.get('password') is None else str(data.get('password'))
    if not tenant or not account or not password:
        raise LoginRejected(400, 'VALIDATION_FAILED', '请填写租户名称、账号和密码')
    if max(len(tenant), len(account), len(password)) > MAX_FIELD:
        raise LoginRejected(400, 'VALIDATION_FAILED', '登录请求无效')
    return {
        'pluginId': PLUGIN_ID,
        'tenantName': tenant,
        'account': account,
        'password': password,
        'deviceType': resolve_device_type(data.get('deviceType')),
    }


def forward_login(base, data, timeout=20):
    payload = login_payload(data)
    origin = normalize_auth_base(base)
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    parts = urlsplit(origin)
    connection_cls = HTTPSConnection if parts.scheme == 'https' else HTTPConnection
    port = parts.port or (443 if parts.scheme == 'https' else 80)
    connection = connection_cls(parts.hostname, port, timeout=timeout)
    try:
        connection.request('POST', LOGIN_PATH, body=body, headers={
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Content-Length': str(len(body)),
        })
        response = connection.getresponse()
        raw = response.read(1_000_000)
        content_type = response.headers.get('Content-Type') or 'application/json'
        return response.status, raw, content_type
    except OSError as exc:
        raise AuthUpstreamError('授权服务暂时不可用') from exc
    finally:
        connection.close()
