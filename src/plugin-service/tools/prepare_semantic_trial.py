"""Download minimal evaluation dependencies from PyPI into an isolated venv.

No user image is read or transmitted. Reuses installed fashion-trial packages.
"""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / 'training_runtime/semantic_eval_env'
CACHE = ROOT / 'training_runtime/semantic_trial_downloads'

def main():
    CACHE.mkdir(exist_ok=True)
    (ENV / 'Lib/site-packages/fashion_trial.pth').write_text(
        str(ROOT / 'training_runtime/fashion_eval_env/Lib/site-packages') + '\n', encoding='utf-8')
    packages = {'fvcore': '0.1.5.post20221221', 'yacs': '0.1.8',
                'cloudpickle': '3.1.2', 'termcolor': '3.2.0', 'tabulate': '0.9.0',
                'einops': '0.8.1', 'kornia': '0.6.4', 'json_tricks': '3.17.3',
                'pycocotools': '2.0.11', 'lvis': '0.5.3',
                'transformers': '4.36.0', 'tokenizers': '0.15.2',
                'huggingface-hub': '0.36.0'}
    sources = []
    for name, version in packages.items():
        from importlib.metadata import version as installed_version, PackageNotFoundError
        try:
            installed = installed_version(name) == version
        except PackageNotFoundError:
            installed = False
        with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json', timeout=30) as response:
            release = json.load(response)
        files = release['urls']
        supported = set(sys_tags())
        matches = [f for f in files if f['filename'].endswith('.whl') and
                   parse_wheel_filename(f['filename'])[3] & supported]
        file = matches[0] if matches else next(f for f in files if f['packagetype'] == 'sdist')
        path = CACHE / file['filename']
        if not path.exists():
            with urllib.request.urlopen(file['url'], timeout=60) as response, path.open('wb') as output:
                while block := response.read(1024 * 1024):
                    output.write(block)
        import hashlib
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != file['digests']['sha256']:
            raise ValueError(f'Download hash mismatch: {path.name}')
        sources.append({'package': name, 'url': file['url'], 'sha256': digest})
        if installed:
            continue
        print(f'Installing {path.name}', flush=True)
        subprocess.run([str(ENV/'Scripts/python.exe'), '-m', 'pip', 'install',
                        '--no-cache-dir', '--no-deps', '--no-build-isolation', '--no-index', str(path)], check=True)
    (CACHE / 'sources.json').write_text(json.dumps(sources, indent=2), encoding='utf-8')

if __name__ == '__main__':
    main()
