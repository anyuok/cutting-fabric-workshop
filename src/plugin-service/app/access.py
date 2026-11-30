"""Optional access gate for an explicitly started trusted-LAN session."""
import secrets
from flask import request, make_response, redirect, jsonify

LOGIN='''<!doctype html><meta charset="utf-8"><title>连接裁片工坊</title>
<h2>连接裁片工坊</h2><p>输入训练电脑启动时显示的连接密码。</p>
<form method="post"><input name="token" type="password" required autocomplete="off">
<button>连接</button></form>'''


def protect_lan(app, token):
    if not token:
        return
    # Session cookies rotate with every server launch, independently of the password.
    session=secrets.token_urlsafe(32)

    @app.before_request
    def gate():
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin=request.headers.get('Origin')
            if origin and origin.rstrip('/')!=request.host_url.rstrip('/'):
                return jsonify(error='拒绝跨站请求'),403
        if request.path=='/connect':
            if request.method=='GET':return LOGIN
            if not secrets.compare_digest(request.form.get('token','').encode('utf-8'),token.encode('utf-8')):
                return LOGIN+'<p>密码不正确</p>',401
            response=make_response(redirect('/'))
            response.set_cookie('garment_session',session,httponly=True,samesite='Strict',secure=request.is_secure)
            response.headers['Cache-Control']='no-store'
            return response
        if not secrets.compare_digest(request.cookies.get('garment_session','').encode('utf-8'),session.encode('utf-8')):
            if request.path.startswith('/api/'):
                return jsonify(error='请先打开 /connect 输入连接密码'),401
            return redirect('/connect')

    app.add_url_rule('/connect',endpoint='lan_connect',view_func=lambda:LOGIN,methods=['GET','POST'])
