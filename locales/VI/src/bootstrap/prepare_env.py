"""Create/reuse a LOCAL Windows virtual environment without downloading anything.

Run via START_FOR_ALL.bat; Python's bundled venv/ensurepip are offline.
Use system-site packages to reuse an already installed NumPy instead of making a
network pip call. All original simulation and validation files stay unchanged.
"""
from __future__ import annotations
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import venv
PROJECT = Path(__file__).resolve().parents[1]
VENV = PROJECT / '.venv'

def valid_version(v):
    try:
        parts = [int(x) for x in str(v).split('.')[:2]]
        return (1, 26) <= tuple(parts) < (3, 0)
    except (ValueError, TypeError):
        return False

def numpy_version_here():
    try:
        import numpy
        return numpy.__version__ if valid_version(numpy.__version__) else None
    except (ImportError, OSError):
        return None

def env_python():
    if os.name == 'nt':
        return VENV / 'Scripts' / 'python.exe'
    return VENV / 'bin' / 'python'

def probe_env():
    exe = env_python()
    if not exe.is_file():
        return None
    script = "import sys,json\ntry:\n import numpy as np\n v=np.__version__\nexcept (ImportError,OSError): v=None\nprint(json.dumps({'prefix':sys.prefix,'version':list(sys.version_info[:2]),'numpy':v}))"
    try:
        r = subprocess.run([str(exe), '-c', script], text=True, capture_output=True, timeout=25)
        if r.returncode:
            return None
        data = json.loads(r.stdout.strip())
        if Path(data['prefix']).resolve() != VENV.resolve():
            return None
        if tuple(data['version']) != tuple(sys.version_info[:2]):
            return None
        return data
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None

def supported_python_version(info):
    """Python 3.14 is permitted; availability is checked on the user's Windows PC."""
    return (3, 11) <= tuple(info[:2]) <= (3, 14)

def main():
    if not supported_python_version(sys.version_info):
        print('ERROR: Can Python 3.11, 3.12, 3.13 hoac 3.14 (Windows 64-bit).')
        return 2
    system_numpy = numpy_version_here()
    existing = probe_env()
    recreate = existing is None or (system_numpy and (not valid_version(existing['numpy'])))
    if recreate:
        if Path(sys.prefix).resolve() == VENV.resolve():
            print('[ERROR] Dang chay trong .venv can thay the. Xoa .venv sau khi dong chuong trinh, roi chay START_FOR_ALL.bat.')
            return 3
        if VENV.exists():
            print('[Setup] Dang tao lai .venv cu khong hop le (khong xoa CORE/OUTPUT).')
            shutil.rmtree(VENV)
        print('[Setup] Tao .venv tu Python', sys.version.split()[0], '(KHONG TAI INTERNET)')
        print('[Setup] Thua huong NumPy da cai tren may:', system_numpy or 'chua co')
        try:
            venv.EnvBuilder(with_pip=True, system_site_packages=True).create(VENV)
        except Exception as exc:
            print('[ERROR] Khong tao duoc .venv:', exc)
            return 3
    else:
        print('[Setup] Su dung lai .venv da co.')
    data = probe_env()
    if data is None:
        print('[ERROR] Moi truong ao vua tao khong khoi dong duoc.')
        return 4
    numpy_ok = valid_version(data['numpy'])
    print('[OK] Moi truong:', env_python())
    if numpy_ok:
        print('[OK] NumPy:', data['numpy'], '(su dung lai ban da cai; KHONG download)')
    else:
        print('[NOTE] May chua co NumPy tuong thich. Khong tu tai goi qua Internet.')
        print('[NOTE] Dashboard, Intel Lab offline, ket qua cu va bao cao van hoat dong.')
        print('[NOTE] Chuc nang mo phong luoi 4x4-7x7 can cai NumPy 1 lan sau neu muon su dung.')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
