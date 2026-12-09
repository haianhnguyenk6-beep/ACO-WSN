"""Verify final NCKH handover integrity, without executing simulations."""
import json, hashlib, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
MAN = ROOT / 'FINAL_SUBMISSION/DELIVERY_MANIFEST.json'

def main():
    if not MAN.exists():
        raise FileNotFoundError(MAN)
    m = json.loads(MAN.read_text(encoding='utf-8'))
    problems = []
    for name, digest in m['sha256_files'].items():
        p = ROOT / name
        if not p.is_file():
            problems.append('MISSING ' + name)
            continue
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            problems.append('MODIFIED ' + name)
    if problems:
        for issue in problems:
            print(issue)
        return 1
    print('FINAL DELIVERY VERIFIED:', len(m['sha256_files']), 'files; SHA-256 all match')
    return 0
if __name__ == '__main__':
    sys.exit(main())
