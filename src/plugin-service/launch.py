"""Local/LAN entry point. A LAN session is opt-in and password protected."""
import argparse
import secrets
import socket
import sys


def main():
    if getattr(sys,'frozen',False) and sys.stdout is None:
        from pathlib import Path
        from app.runtime import data_root
        worker=len(sys.argv)==3 and sys.argv[1]=='--train-job'
        log=Path(sys.argv[2]).resolve().parent/'output.log' if worker else data_root()/'logs/app.log'
        log.parent.mkdir(parents=True,exist_ok=True)
        sys.stdout=sys.stderr=log.open('a',encoding='utf-8',buffering=1)
    if len(sys.argv)==3 and sys.argv[1]=='--train-job':
        from tools.train_decoder import run
        run(sys.argv[2])
        return
    parser=argparse.ArgumentParser(description='裁片工坊：本机或可信局域网工作台')
    parser.add_argument('--lan',action='store_true',help='允许局域网电脑连接；显示临时密码')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true',help='不自动打开浏览器')
    args=parser.parse_args()
    if not 1<=args.port<=65535:parser.error('端口范围为 1～65535')
    from server import app
    from app.access import protect_lan
    if args.lan:
        token=secrets.token_urlsafe(18)
        protect_lan(app,token)
        print('仅供可信局域网使用；图片、样本和训练任务保存在这台训练电脑。',flush=True)
        print('连接密码：'+token,flush=True)
        for address in sorted(set(socket.gethostbyname_ex(socket.gethostname())[2])):
            if not address.startswith('127.'):
                print(f'连接地址：http://{address}:{args.port}/connect',flush=True)
    if getattr(sys,'frozen',False) and not args.no_browser:
        import threading,webbrowser
        threading.Timer(1,lambda:webbrowser.open(f'http://127.0.0.1:{args.port}'+('/connect' if args.lan else '/'))).start()
    app.run(host='0.0.0.0' if args.lan else '127.0.0.1',port=args.port,debug=False)


if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
