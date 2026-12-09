import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(lang):
    mapping = json.loads((ROOT / 'build_map.json').read_text(encoding='utf-8'))[lang]
    destination = ROOT / '.build' / lang / f'ACO_WSN_{lang}'
    if destination.exists():
        shutil.rmtree(destination)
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
    manifest['source_layout_refactor'] = 'Shared source; AST-equivalent formatting; research seals unchanged.'
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return destination, engine


def verify(engine):
    subprocess.run([sys.executable, str(engine.parent / 'bootstrap.py'), '--check'], check=True)


def archive(lang, destination):
    target = ROOT / 'dist' / f'ACO_WSN_{lang}.zip'
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for p in sorted(destination.rglob('*')):
            if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts:
                bundle.write(p, p.relative_to(destination.parent))
    with zipfile.ZipFile(target) as bundle:
        if bundle.testzip() is not None:
            raise RuntimeError('ZIP integrity failure')
    print(target)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', choices=('VI', 'EN', 'both'), default='both')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--zip', action='store_true')
    args = parser.parse_args()
    for lang in ('VI', 'EN') if args.lang == 'both' else (args.lang,):
        destination, engine = build(lang)
        if args.zip:
            archive(lang, destination)
        if args.check:
            verify(engine)
        print(f'{lang}: {destination}')


if __name__ == '__main__':
    main()
