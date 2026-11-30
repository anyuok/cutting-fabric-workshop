"""Install pinned SAM2 source/checkpoint without updating an existing model."""
from pathlib import Path
import hashlib,subprocess,urllib.request,json,importlib.metadata
ROOT=Path(__file__).resolve().parents[1]
COMMIT='2b90b9f5ceec907a1c18123530e92e794ad901a4'
SHA='65b50056e05bcb13694174f51bb6da89c894b57b75ccdf0ba6352c597c5d1125'
URL='https://dl.fbaipublicfiles.com/segment_anything_2/072824/sam2_hiera_tiny.pt'
def main():
    repo=ROOT/'training_runtime/sam2';repo.parent.mkdir(exist_ok=True)
    if not repo.exists():
        subprocess.run(['git','clone','https://github.com/facebookresearch/sam2.git',str(repo)],check=True)
        subprocess.run(['git','-C',str(repo),'checkout','--detach',COMMIT],check=True)
    actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if actual!=COMMIT:raise RuntimeError('SAM2 源码版本不同，请先检查，不会自动覆盖')
    checkpoint=ROOT/'training_runtime/checkpoints/sam2_hiera_tiny.pt';checkpoint.parent.mkdir(exist_ok=True)
    if not checkpoint.exists():
        tmp=checkpoint.with_suffix('.download');urllib.request.urlretrieve(URL,tmp)
        if hashlib.sha256(tmp.read_bytes()).hexdigest()!=SHA:raise RuntimeError('下载模型校验失败')
        tmp.replace(checkpoint)
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=SHA:raise RuntimeError('基础检查点与固定版本不符')
    manifest={'architecture':'SAM2 Hiera Tiny (original SAM2)','commit':COMMIT,'checkpoint_sha256':SHA,'checkpoint_url':URL,'license':'Apache-2.0','dependencies':{p:importlib.metadata.version(p) for p in ['torch','torchvision','hydra-core','iopath','psutil']},'training':'mask decoder only, CPU','updates':'manual, never overwrite automatically'}
    (ROOT/'training_runtime/manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('Training environment and pinned model verified.')
if __name__=='__main__':main()
