"""Create internal review archives from explicit resources, excluding user data."""
import hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def archive(path,files,prefix):
    temp=path.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for source,relative in files:
            parts=relative.parts
            private=parts[0] in ('local_data','reference') or (parts[0]=='_internal' and len(parts)>1 and parts[1] in ('local_data','reference'))
            if private or any(part in ('.git','__pycache__') for part in parts):raise ValueError(f'用户数据或缓存不可进入交付包：{relative}')
            z.write(source,str(Path(prefix)/relative))
    temp.replace(path)
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    return {'file':path.name,'bytes':path.stat().st_size,'sha256':digest.hexdigest(),'files':len(files)}

def main():
    output=ROOT/'delivery';output.mkdir(exist_ok=True)
    built=ROOT/'build/win32-amd64/dist/GarmentWorkbench'
    if not (built/'GarmentWorkbench.exe').exists():raise ValueError('请先构建并验收 Windows 应用')
    windows=[(p,p.relative_to(built)) for p in built.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    windows.append((ROOT/'docs/交付包使用说明.md',Path('README.md')))
    source=[]
    for folder in ('app','tools','docs'):
        source.extend((p,p.relative_to(ROOT)) for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for pattern in ('requirements*.txt','*.command','操作指南.md','server.py','launch.py'):
        source.extend((p,p.relative_to(ROOT)) for p in ROOT.glob(pattern))
    for name in ('encoder.onnx','decoder.onnx','background.onnx','clothing.onnx','clothing_config.json','clothing_preprocessor_config.json'):
        p=ROOT/'models'/name;source.append((p,p.relative_to(ROOT)))
    for name in ('manifest.json','checkpoints/sam2_hiera_tiny.pt'):
        p=ROOT/'training_runtime'/name;source.append((p,p.relative_to(ROOT)))
    # SAM2 is cloned at its pinned commit by setup_training.py; do not copy .git.
    reports=[archive(output/'GarmentWorkbench-Windows-x64-review.zip',windows,'GarmentWorkbench'),archive(output/'GarmentWorkbench-Mac-source-review.zip',source,'GarmentWorkbenchMacSource')]
    for report in reports:
        with zipfile.ZipFile(output/report['file']) as z:
            if z.testzip() is not None:raise ValueError('压缩包完整性校验失败')
    (output/'manifest.json').write_text(json.dumps({'scope':'内部技术验收；第三方服饰权重商业分发许可待确认','artifacts':reports},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(reports))

if __name__=='__main__':main()
