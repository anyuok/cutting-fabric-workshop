"""Build on the target OS/architecture. Never include user samples in a release."""
import platform,subprocess,sys,importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    tag=f'{sys.platform}-{platform.machine().lower()}'
    output=ROOT/'build'/tag;output.mkdir(parents=True,exist_ok=True)
    sam=ROOT/'training_runtime/sam2'
    resources=[('app','app'),('操作指南.md','.'),('training_runtime/manifest.json','training_runtime'),('training_runtime/checkpoints/sam2_hiera_tiny.pt','training_runtime/checkpoints'),('training_runtime/sam2/sam2','training_runtime/sam2/sam2'),('training_runtime/sam2/LICENSE','licenses/SAM2')]
    resources.extend((f'models/{name}', 'models') for name in ('encoder.onnx','decoder.onnx','background.onnx','clothing.onnx','clothing_config.json','clothing_preprocessor_config.json'))
    for source,_ in resources:
        if not (ROOT/source).exists():raise FileNotFoundError(source)
    command=[sys.executable,'-m','PyInstaller','--noconfirm','--onedir','--noupx','--name','GarmentWorkbench','--paths',str(sam),'--distpath',str(output/'dist'),'--workpath',str(output/'work'),'--specpath',str(output)]
    if sys.platform=='darwin':
        command+=['--windowed','--osx-bundle-identifier','com.garmentworkbench.desktop','--target-architecture',platform.machine()]
    for package in ('sam2','hydra','iopath'):
        command+=['--collect-submodules',package]
    for package in ('sam2','hydra','omegaconf'):
        command+=['--collect-data',package]
    command+=['--collect-all','onnxruntime','--copy-metadata','torch','--copy-metadata','torchvision']
    # Recent torchvision loads _C_stable dynamically; generic hooks may omit it.
    vision=Path(importlib.util.find_spec('torchvision').origin).parent
    for extension in vision.glob('*.pyd'):
        command+=['--add-binary',f'{extension}:torchvision']
    command+=['--collect-binaries','torchvision']
    for source,dest in resources:command+=['--add-data',f'{ROOT/source}:{dest}']
    command.append(str(ROOT/'launch.py'))
    with (output/'build.log').open('w',encoding='utf-8') as log:
        subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,check=True)
    print(output/('dist/GarmentWorkbench.app' if sys.platform=='darwin' else 'dist/GarmentWorkbench'))

if __name__=='__main__':main()
