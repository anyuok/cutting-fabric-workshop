"""Build a no-model local backend onedir for Electron (target OS/arch only).

Does not include models/, training_runtime/, or user local_data/.
Windows --add-data uses ';' separators (PyInstaller requirement).
"""
from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent.parent
WEB_APP = REPO / 'src' / 'plugin-web' / 'app'
NAME = 'GarmentWorkbenchBackend'


def data_sep() -> str:
    return ';' if sys.platform == 'win32' else ':'


def main() -> None:
    if not (WEB_APP / 'index.html').is_file():
        raise FileNotFoundError(WEB_APP / 'index.html')
    guide = ROOT / '操作指南.md'
    if not guide.is_file():
        raise FileNotFoundError(guide)

    tag = f'{sys.platform}-{platform.machine().lower()}'
    output = ROOT / 'build' / f'electron-no-model-{tag}'
    output.mkdir(parents=True, exist_ok=True)
    sep = data_sep()

    command = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--onedir', '--noupx',
        '--name', NAME,
        '--distpath', str(output / 'dist'),
        '--workpath', str(output / 'work'),
        '--specpath', str(output),
        '--paths', str(ROOT),
        # Keep console for diagnostics; Electron hides the window via windowsHide.
        '--console',
        # Core runtime packages used by server.py / app/*
        # collect-all for numpy/Pillow/etc is required on clean CI images;
        # analysis-only hooks often miss them and the frozen exe then fails at
        # startup with ModuleNotFoundError (seen on GitHub-built installers).
        '--collect-all', 'flask',
        '--collect-all', 'psd_tools',
        '--collect-all', 'numpy',
        '--collect-all', 'PIL',
        # Do NOT collect onnxruntime into the Electron no-model bundle.
        # GitHub macos-latest wheels target macOS 14+; older Macs then crash at
        # import with "built for macOS 14.0 which is newer than running OS".
        # PSD one-click cut works without it; smart/foreground degrade via ort=None.
        '--collect-all', 'cv2',
        '--collect-all', 'psutil',
        '--hidden-import', 'app',
        '--hidden-import', 'server',
        '--hidden-import', 'numpy',
        '--hidden-import', 'PIL',
        '--hidden-import', 'cv2',
        '--hidden-import', 'psutil',
        '--add-data', f'{ROOT / "app"}{sep}app',
        '--add-data', f'{guide}{sep}.',
        '--add-data', f'{WEB_APP}{sep}plugin-web/app',
        str(ROOT / 'launch.py'),
    ]

    log_path = output / 'build.log'
    with log_path.open('w', encoding='utf-8') as log:
        log.write(' '.join(command) + '\n\n')
        log.flush()
        subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)

    dist = output / 'dist' / NAME
    exe = dist / (f'{NAME}.exe' if sys.platform == 'win32' else NAME)
    if not exe.is_file():
        raise FileNotFoundError(exe)
    print(dist)


if __name__ == '__main__':
    main()
