"""One entrypoint for the consolidated ACO-WSN research demo.

Uses only the Python standard library for bootstrapping and offline dashboard.
Generated, frozen and report outputs have a single physical home: OUTPUT/.
Legacy internal output paths are junctions on Windows and directory symlinks on
POSIX, so frozen policies and SHA-256 seals are not modified.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
PROJECT = Path(__file__).resolve().parents[1]
ENGINE = PROJECT / 'CORE' / 'ENGINE'
OUTPUT = PROJECT / 'OUTPUT'
PATH_MAP = PROJECT / 'CORE' / 'path_map.json'

def _make_link(link: Path, target: Path) -> str:
    if link.is_symlink():
        if link.resolve() == target.resolve():
            return 'already linked'
        raise RuntimeError(f'Wrong link found: {link}')
    if link.exists():
        if link.resolve() == target.resolve():
            return 'already linked'
        raise RuntimeError(f'An unexpected folder exists: {link}; move it out of the project first')
    if os.name == 'nt':
        proc = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(link), str(target)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf8', errors='replace', timeout=15)
        if proc.returncode != 0:
            raise OSError(f'Could not create directory junction: {proc.stdout.strip()}')
    else:
        link.symlink_to(target, target_is_directory=True)
    if not link.is_dir() or link.resolve() != target.resolve():
        raise RuntimeError(f'Bad link after creation: {link}')
    return 'linked'

def prepare_paths():
    mapping = json.loads(PATH_MAP.read_text(encoding='utf8'))
    created = []
    for legacy, relative in mapping.items():
        if '/' in legacy or '\\' in legacy or legacy in ('.', '..'):
            raise RuntimeError('Invalid mapped alias')
        target = PROJECT / relative
        if not target.is_dir():
            raise FileNotFoundError(f'Missing frozen output: {target}')
        created.append((legacy, _make_link(ENGINE / legacy, target)))
    return created

def verify_fast():
    sys.path.insert(0, str(ENGINE))
    os.chdir(ENGINE)
    from app import check_seal_light
    from intel_lab import read_status
    p = check_seal_light()
    s = read_status()
    if not s.get('connectivity_ready'):
        raise RuntimeError('Intel Lab bundled PDR is missing or corrupted')
    print('[OK] Validation seal: 15/15; Intel PDR records:', s['connectivity_records'])
    return p

def run_tests():
    proc = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-q'], cwd=ENGINE)
    if proc.returncode:
        return proc.returncode
    verify = subprocess.run([sys.executable, 'verify_delivery.py'], cwd=ENGINE)
    return verify.returncode

def maybe_install_numpy():
    from app import numpy_ready
    if numpy_ready():
        import numpy
        print('[OK] NumPy:', numpy.__version__)
        return
    if os.environ.get('ACO_AUTO_INSTALL_NUMPY') != '1':
        print('[Note] No NumPy. Offline Intel Lab/dashboard still work.')
        print('For grid simulations, install: python -m pip install "numpy>=1.26,<3"')
        return
    print('[Setup] Installing NumPy for grid simulation (if Internet available).')
    try:
        p = subprocess.run([sys.executable, '-m', 'pip', 'install', 'numpy>=1.26,<3'], timeout=90)
        if p.returncode:
            print('[Note] NumPy install failed; dashboard is still usable.')
    except (OSError, subprocess.TimeoutExpired) as e:
        print('[Note] NumPy install unavailable:', e)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='Check paths, seals and tests, then exit')
    parser.add_argument('--full-study', action='store_true', help='Recompute main and lifetime experiments')
    opts = parser.parse_args()
    print('ACO-WSN | ONE START FOR ALL')
    print('SOURCE: CORE/ENGINE  |  RESULTS: OUTPUT/')
    try:
        links = prepare_paths()
        print(f'[OK] Connected {len(links)} historical output folders to OUTPUT/.')
        verify_fast()
        if opts.check:
            return run_tests()
        if opts.full_study:
            fresh = OUTPUT / '03_KET_QUA_CHAY_LAI'
            fresh.mkdir(exist_ok=True)
            cmds = [[sys.executable, 'paper_research.py', '--mode', 'full', '--out', str(fresh / 'NCKH_REPORT')], [sys.executable, 'lifetime_study.py', '--mode', 'full', '--out', str(fresh / 'LIFETIME_REPORT')]]
            for cmd in cmds:
                ret = subprocess.run(cmd, cwd=ENGINE).returncode
                if ret:
                    return ret
            return 0
        maybe_install_numpy()
        from launch import main as start_dashboard
        return start_dashboard()
    except KeyboardInterrupt:
        return 0
    except Exception:
        traceback.print_exc()
        print('\nKhong mo duoc demo. Kiem tra dia chi folder, Python 3.11-3.14, va file ZIP da giai nen.')
        return 1
if __name__ == '__main__':
    sys.exit(main())
