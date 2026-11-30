"""Exercise the installed executable using temporary user data and real training."""
import argparse,base64,io,json,os,shutil,socket,subprocess,tempfile,time,urllib.request,sys
import psutil
import numpy as np
from PIL import Image
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('executable');args=parser.parse_args()
    exe=Path(args.executable).resolve()
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    def request(path,data=None):
        body=json.dumps(data).encode() if data is not None else None
        r=urllib.request.urlopen(urllib.request.Request(url+path,data=body,headers={'Content-Type':'application/json'}),timeout=60)
        return json.load(r)
    report={}
    with tempfile.TemporaryDirectory(prefix='garment-package-') as temp:
        data=Path(temp);record_path=next((ROOT/'local_data/samples').glob('*/record.json'),None)
        if record_path is None:raise ValueError('验收需要自己的服装样本，请先收录一个样本，再运行验收脚本')
        sample=record_path.parent
        shutil.copytree(sample,data/'local_data/samples'/sample.name)
        record=data/'local_data/samples'/sample.name/'record.json';meta=json.loads(record.read_text(encoding='utf-8'));meta.update(status='confirmed',split='train');record.write_text(json.dumps(meta),encoding='utf-8')
        env=dict(os.environ,GARMENT_DATA_DIR=str(data))
        with (data/'server.log').open('w') as log:
            process=subprocess.Popen([str(exe),'--no-browser','--port',str(port)],env=env,cwd=temp,stdout=log,stderr=log)
            try:
                deadline=time.monotonic()+90
                while True:
                    if process.poll() is not None:raise RuntimeError((data/'server.log').read_text(errors='replace'))
                    try:status=request('/api/training');break
                    except (OSError,ValueError):
                        if time.monotonic()>deadline:raise
                        time.sleep(.5)
                assert status['readiness']['environment'],status
                assert urllib.request.urlopen(url).status==200
                assert urllib.request.urlopen(url+'/app/main.js').status==200
                from app.psd_export import build_psd
                pixels=np.full((40,50,3),180,np.uint8);piece=np.zeros((40,50),np.uint8);piece[10:30,10:30]=255
                psd=build_psd(pixels,np.full_like(piece,255),[{'name':'test sleeve','mask_array':piece}])
                boundary='garment-acceptance-upload'
                upload=(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="test.psd"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+psd+f'\r\n--{boundary}--\r\n'.encode())
                imported=json.load(urllib.request.urlopen(urllib.request.Request(url+'/api/samples/import-psd',data=upload,headers={'Content-Type':'multipart/form-data; boundary='+boundary}),timeout=60))
                assert imported['results'][0]['added']==1,imported
                imported_rows=request('/api/samples')['samples']
                assert any(r['part']=='test sleeve' and r['status']=='pending' for r in imported_rows)
                report['psd_samples']='pending import ok'
                image='data:image/png;base64,'+base64.b64encode((sample/'image.png').read_bytes()).decode()
                started=time.monotonic();foreground=request('/api/foreground',{'image':image})
                alpha=np.array(Image.open(io.BytesIO(base64.b64decode(foreground['mask'].split(',')[1]))))
                assert alpha.max()>127 and alpha.min()<127
                report['foreground_seconds']=round(time.monotonic()-started,2)
                import cv2
                mask=np.array(Image.open(sample/'mask.png').convert('L'))
                y,x=np.unravel_index(cv2.distanceTransform((mask>127).astype(np.uint8),cv2.DIST_L2,5).argmax(),mask.shape)
                selection=request('/api/segment',{'image':image,'positive':[[int(x),int(y)]],'negative':[]})
                selected=np.array(Image.open(io.BytesIO(base64.b64decode(selection['mask'].split(',')[1]))))
                assert selected.shape==mask.shape and selected[y,x]>127
                report['point_selection']='ok'
                job=request('/api/training/start',{'smoke':True});report['job']=job['id']
                deadline=time.monotonic()+180
                while True:
                    status=request('/api/training')['job']
                    if status['status'] not in ('running','starting'):break
                    if time.monotonic()>deadline:raise TimeoutError('packaged training timeout')
                    time.sleep(1)
                assert status['status']=='completed',status
                assert status['step']==3 and not status['eligible'],status
                candidate=data/'local_data/training'/job['id']/'candidate.pt'
                assert candidate.stat().st_size>100000000
                report.update(training=status['status'],steps=status['step'],candidate_bytes=candidate.stat().st_size,resources='ok',executable=str(exe))
            finally:
                # The worker writes completed before torch finishes interpreter shutdown.
                children=psutil.Process(process.pid).children(recursive=True) if process.poll() is None else []
                workers=[]
                for child in children:
                    try:
                        if '--train-job' in child.cmdline():workers.append(child)
                    except psutil.Error:pass
                _,alive=psutil.wait_procs(workers,timeout=30)
                for worker in alive:worker.terminate()
                psutil.wait_procs(alive,timeout=10)
                if process.poll() is None:process.terminate()
                process.wait(timeout=20)
                # Retain logs on failure as well as success.
                target=ROOT/'reference/packaging';target.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(data/'server.log',target/'server.log')
    (ROOT/'reference/packaging/acceptance.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))

if __name__=='__main__':main()
