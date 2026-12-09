"""Fail fast if the build Python is missing runtime deps for the Electron backend."""
from __future__ import annotations

import importlib
import sys

# Electron no-model freeze does not ship onnxruntime (see build_backend_no_model.py).
# Still require the rest so PSD/Flask backend can start on older macOS hosts.
REQUIRED = (
    'numpy',
    'PIL',
    'cv2',
    'flask',
    'psd_tools',
    'psutil',
)


def main() -> int:
    missing = []
    versions = []
    for name in REQUIRED:
        try:
            mod = importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001 - surface any import failure
            missing.append(f'{name}: {exc}')
            continue
        version = getattr(mod, '__version__', 'unknown')
        versions.append(f'{name}={version}')
    if missing:
        print('backend deps missing:', file=sys.stderr)
        for item in missing:
            print(f'  - {item}', file=sys.stderr)
        return 1
    print('backend deps ok:', ', '.join(versions))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
