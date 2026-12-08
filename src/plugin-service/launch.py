"""Local/LAN entry point. LAN access is opt-in and currently opens without a password."""
import argparse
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
    if len(sys.argv)>=2 and sys.argv[1]=='--batch-cut':
        # Electron local batch worker: GarmentWorkbenchBackend.exe --batch-cut --source ... 
        from app.batch_cut import main as batch_main
        raise SystemExit(batch_main(sys.argv[2:]))
    parser=argparse.ArgumentParser(description='裁片工坊：本机或可信局域网工作台')
    parser.add_argument('--lan',action='store_true',help='允许局域网电脑直接打开，不校验连接密码')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true',help='不自动打开浏览器')
    args=parser.parse_args()
    if not 1<=args.port<=65535:parser.error('端口范围为 1～65535')
    from server import app
    if args.lan:
        print('局域网可直接打开，本次不校验连接密码。图片、样本和训练任务保存在这台电脑。',flush=True)
        for address in sorted(set(socket.gethostbyname_ex(socket.gethostname())[2])):
            if not address.startswith('127.'):
                print(f'连接地址：http://{address}:{args.port}/',flush=True)
    if getattr(sys,'frozen',False) and not args.no_browser:
        import threading,webbrowser
        threading.Timer(1,lambda:webbrowser.open(f'http://127.0.0.1:{args.port}'+('/connect' if args.lan else '/'))).start()
    app.run(host='0.0.0.0' if args.lan else '127.0.0.1',port=args.port,debug=False)


if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
