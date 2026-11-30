"""Resume public model downloads by ranges, verifying the publisher's LFS SHA256."""
import argparse,hashlib,json,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def fetch(repo,filename,destination):
    def metadata(url):
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url,timeout=30) as response:return json.load(response)
            except Exception:
                if attempt==2:raise
    info=metadata('https://huggingface.co/api/models/'+repo);revision=info['sha']
    tree=metadata('https://huggingface.co/api/models/'+repo+'/tree/'+revision)
    entry=next(r for r in tree if r['path']==filename);size=entry['size'];expected=entry['lfs']['oid']
    destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    parts=destination.parent/(destination.name+'.parts');parts.mkdir(exist_ok=True)
    url='https://huggingface.co/'+repo+'/resolve/'+revision+'/'+filename+'?download=true'
    ranges=[(a,min(a+4*1024*1024,size)-1) for a in range(0,size,4*1024*1024)]
    def chunk(pair):
        a,b=pair;path=parts/str(a)
        if path.exists() and path.stat().st_size==b-a+1:return path
        for attempt in range(3):
            try:
                request=urllib.request.Request(url+'&part='+str(a),headers={'Range':f'bytes={a}-{b}'})
                with urllib.request.urlopen(request,timeout=40) as response:
                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {a}-{b}/{size}':raise ValueError('模型下载分段不匹配')
                    data=response.read()
                if len(data)!=b-a+1:raise ValueError('模型分段未下载完整')
                path.write_bytes(data);return path
            except Exception:
                if attempt==2:raise
    with ThreadPoolExecutor(max_workers=6) as pool:
        paths=[]
        for i,path in enumerate(pool.map(chunk,ranges)):
            paths.append(path)
            if i%10==0:print(f'Downloaded {i+1}/{len(ranges)} chunks',flush=True)
    temp=destination.with_suffix('.download');digest=hashlib.sha256()
    with temp.open('wb') as output:
        for path in paths:
            data=path.read_bytes();output.write(data);digest.update(data)
    if digest.hexdigest()!=expected:raise ValueError('模型 SHA256 校验失败')
    temp.replace(destination)
    destination.with_suffix('.source.json').write_text(json.dumps({'repo':repo,'revision':revision,'file':filename,'sha256':expected,'bytes':size},indent=2),encoding='utf-8')
    print('Verified',str(destination),expected,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('repo');parser.add_argument('filename');parser.add_argument('destination');args=parser.parse_args()
    fetch(args.repo,args.filename,args.destination)
