import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.auth_upstream import PLUGIN_ID, forward_login, normalize_auth_base, resolve_auth_base


class _LoginHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('Content-Length', '0'))
        self.server.seen_path = self.path
        self.server.seen = json.loads(self.rfile.read(length).decode('utf-8'))
        body = json.dumps({
            'accessToken': 'issued',
            'refreshToken': 'refresh',
            'userId': 'admin',
            'tenantId': 1,
        }).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


class AuthUpstreamTests(unittest.TestCase):
    def test_env_overrides_the_packaged_default(self):
        self.assertEqual(resolve_auth_base(environ={'GARMENT_AUTH_BASE_URL': 'https://auth.example.com/'}), 'https://auth.example.com')
        self.assertEqual(resolve_auth_base(environ={}, candidates=()), 'https://app.jomalls.com')

    def test_base_url_rejects_credentials_and_paths(self):
        with self.assertRaises(Exception):
            normalize_auth_base('https://user:pass@app.jomalls.com')
        with self.assertRaises(Exception):
            normalize_auth_base('https://app.jomalls.com/auth')

    def test_forward_forces_plugin_id_and_returns_the_token(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), _LoginHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            status, raw, content_type = forward_login(
                f'http://127.0.0.1:{port}',
                {
                    'realm': 'ops',
                    'tenantName': ' test ',
                    'account': ' admin ',
                    'password': '123456',
                    'deviceType': 'macos',
                },
            )
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
        self.assertEqual(status, 200)
        self.assertIn('application/json', content_type)
        self.assertEqual(json.loads(raw)['accessToken'], 'issued')
        self.assertEqual(server.seen_path, '/api/v1/auth/client/login')
        self.assertEqual(server.seen, {
            'pluginId': PLUGIN_ID,
            'tenantName': 'test',
            'account': 'admin',
            'password': '123456',
            'deviceType': 'macos',
        })


if __name__ == '__main__':
    unittest.main()
