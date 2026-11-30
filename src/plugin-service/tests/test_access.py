import unittest
from flask import Flask
from app.access import protect_lan


class AccessTests(unittest.TestCase):
    def client(self, token='secret'):
        app=Flask(__name__)
        protect_lan(app,token)
        app.add_url_rule('/api/test',view_func=lambda:'ok',methods=['GET','POST'])
        return app.test_client()

    def test_local_mode_unchanged(self):
        self.assertEqual(self.client(None).get('/api/test').status_code,200)

    def test_login_required_and_wrong_password_rejected(self):
        c=self.client()
        self.assertEqual(c.get('/api/test').status_code,401)
        self.assertEqual(c.post('/connect',data={'token':'wrong'}).status_code,401)
        self.assertEqual(c.post('/connect',data={'token':'secret'}).status_code,302)
        self.assertEqual(c.get('/api/test').status_code,200)

    def test_cross_origin_write_rejected_even_after_login(self):
        c=self.client();c.post('/connect',data={'token':'secret'})
        self.assertEqual(c.post('/api/test',headers={'Origin':'https://evil.example'}).status_code,403)
        self.assertEqual(c.post('/api/test',headers={'Origin':'http://localhost'}).status_code,200)

    def test_unicode_password_is_rejected_and_old_session_expires(self):
        c=self.client()
        self.assertEqual(c.post('/connect',data={'token':'错误密码'}).status_code,401)
        c.post('/connect',data={'token':'secret'})
        old=c.get_cookie('garment_session').value
        restarted=self.client();restarted.set_cookie('garment_session',old)
        self.assertEqual(restarted.get('/api/test').status_code,401)
