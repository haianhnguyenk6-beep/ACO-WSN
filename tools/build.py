import argparse
import hashlib
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def mapping_for(lang):
    return json.loads((ROOT / 'build_map.json').read_text(encoding='utf-8'))[lang]


def fingerprint(lang, mapping):
    h = hashlib.sha256()
    for name, source in sorted(mapping.items()):
        h.update(json.dumps([name, source, digest(ROOT / source)], ensure_ascii=False).encode())
    h.update(digest(Path(__file__).resolve()).encode())
    return h.hexdigest()


def check_locked():
    folder = ROOT / 'research' / 'locked'
    for name, expected in json.loads((folder / 'SHA256.json').read_text(encoding='utf-8')).items():
        if digest(folder / name) != expected:
            raise RuntimeError(f'Locked research source changed: {name}')


def require_stopped(lang):
    for port in ((5443, 5453) if lang == 'VI' else (5444, 5454)):
        with socket.socket() as sock:
            sock.settimeout(0.25)
            if sock.connect_ex(('127.0.0.1', port)) == 0:
                raise RuntimeError(f'Close the running {lang} demo before rebuilding (port {port}).')


def materialize(mapping, destination):
    for relative, source in mapping.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, target)
    engine = next(destination.rglob('CORE/ENGINE'))
    project = engine.parent.parent
    aliases = json.loads((engine.parent / 'path_map.json').read_text(encoding='utf-8'))
    manifest_path = project / aliases['FINAL_SUBMISSION'] / 'DELIVERY_MANIFEST.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    for name in manifest['sha256_files']:
        first, _, rest = name.partition('/')
        path = project / aliases[first] / rest if first in aliases else engine / name
        if not path.is_file():
            raise FileNotFoundError(path)
        manifest['sha256_files'][name] = digest(path)
    manifest['count'] = len(manifest['sha256_files'])
    manifest['source_layout_refactor'] = 'Delivery checksums only; not new scientific validation.'
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return engine.relative_to(destination)


def preserve_embedded_copy(lang, destination, stage):
    prefix = 'Bai_Lam' if lang == 'VI' else 'Project'
    original = Path(prefix) / f'Presentation_{lang}.pptx'
    saved = Path(prefix) / f'Presentation_{lang}_Embedded.pptx'
    catalog = Path(prefix) / 'Office_Addin' / 'Catalog' / f'ACO_WSN_{lang}.xml'
    previous = destination / saved
    if not previous.is_file() or previous.is_symlink():
        return
    # Only carry over a locally inserted deck when its source and Add-in
    # manifest have not changed. Otherwise retain it in the private backup.
    for relative in (original, catalog):
        old, new = destination / relative, stage / relative
        if not old.is_file() or not new.is_file() or digest(old) != digest(new):
            print('Presentation or Add-in catalog changed; previous Embedded copy stays in backup.')
            return
    if (stage / saved).exists():
        raise RuntimeError('Local Embedded copy must not be a mapped release file')
    shutil.copyfile(previous, stage / saved)
    print('Local Embedded copy retained; the launcher will verify its Add-in before opening.')


def build(lang, ensure=False):
    mapping = mapping_for(lang)
    check_locked()
    signature = fingerprint(lang, mapping)
    destination = ROOT / '.build' / lang / f'ACO_WSN_{lang}'
    stamp = destination / '.source_fingerprint'
    if ensure and stamp.is_file() and stamp.read_text() == signature and all((destination / name).is_file() for name in mapping):
        return destination, next(destination.rglob('CORE/ENGINE'))
    require_stopped(lang)
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.stage-', dir=destination.parent))
    backup = None
    try:
        engine = materialize(mapping, stage)
        if fingerprint(lang, mapping) != signature:
            raise RuntimeError('Source changed during build; retry.')
        if destination.exists():
            preserve_embedded_copy(lang, destination, stage)
            for relative in ('Bai_Lam/Office_Addin/Local_TLS', 'Project/Office_Addin/Local_TLS', 'Bai_Lam/.venv_addin', 'Project/.venv_addin'):
                old = destination / relative
                if old.is_dir():
                    shutil.copytree(old, stage / relative, symlinks=True)
            backup = destination.with_name(f'.previous-{time.time_ns()}')
            destination.rename(backup)
        (stage / '.source_fingerprint').write_text(signature)
        try:
            stage.rename(destination)
        except OSError:
            if backup is not None:
                backup.rename(destination)
            raise
        if backup is not None:
            print(f'Previous build retained: {backup}. Recover edited slides from it if needed. Keep local backups private.')
        return destination, destination / engine
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def verify(engine):
    subprocess.run([sys.executable, str(engine.parent / 'bootstrap.py'), '--check'], check=True)


def archive(lang, destination):
    target = ROOT / 'dist' / f'ACO_WSN_{lang}.zip'
    target.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix='.zip', delete=False) as stream:
        staged = Path(stream.name)
    try:
        with zipfile.ZipFile(staged, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for name in sorted(mapping_for(lang)):
                p = destination / name
                if p.is_symlink() or not p.is_file():
                    raise RuntimeError(f'Invalid package file: {name}')
                bundle.write(p, p.relative_to(destination.parent))
        with zipfile.ZipFile(staged) as bundle:
            if bundle.testzip() is not None:
                raise RuntimeError('ZIP integrity failure')
        staged.replace(target)
        print(target)
    finally:
        staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', choices=('VI', 'EN', 'both'), default='both')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--zip', action='store_true')
    parser.add_argument('--ensure', action='store_true')
    args = parser.parse_args()
    for lang in ('VI', 'EN') if args.lang == 'both' else (args.lang,):
        destination, engine = build(lang, ensure=args.ensure and not (args.check or args.zip))
        if args.check or args.zip:
            verify(engine)
        if args.zip:
            archive(lang, destination)
        print(f'{lang}: {destination}')


if __name__ == '__main__':
    main()
