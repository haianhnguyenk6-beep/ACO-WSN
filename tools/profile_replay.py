import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ('intel48', 'intel54', 'syn5', 'syn7')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def peak_rss_mib():
    try:
        import resource
    except ImportError:
        return None
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(rss / (1048576 if sys.platform == 'darwin' else 1024), 2)


def measure(lang, dataset, repeat):
    destination = ROOT / '.build' / lang / f'ACO_WSN_{lang}'
    engine = next(destination.rglob('CORE/ENGINE'))
    boot = load_module('profile_bootstrap', engine.parent / 'bootstrap.py')
    boot.prepare_paths()
    boot.verify_fast()
    import app
    server = load_module('profile_office', next(destination.rglob('Office_Addin/server.py')))
    for iteration in range(1, repeat + 1):
        wall, cpu = time.perf_counter(), time.process_time()
        result = server.replay(app, f'dataset={dataset}&greedy=1&hc=1')
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        if not result['replay']['verified']:
            raise RuntimeError('Replay verification failed')
        print(json.dumps({
            'language': lang, 'dataset': dataset, 'iteration': iteration,
            'wall_seconds': round(wall, 3), 'cpu_seconds': round(cpu, 3),
            'peak_rss_mib': peak_rss_mib(), 'verified_metrics': result['replay']['matched_metrics'],
            'response_mib': round(len(json.dumps(result).encode('utf-8')) / 1048576, 3),
            'python': platform.python_version(), 'platform': platform.system(),
        }), flush=True)
        del result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', choices=('VI', 'EN'), default='VI')
    parser.add_argument('--repeat', type=int, choices=range(1, 6), default=2)
    parser.add_argument('--dataset', choices=DATASETS)
    parser.add_argument('--worker', action='store_true')
    args = parser.parse_args()
    if args.worker:
        if not args.dataset:
            parser.error('--worker requires --dataset')
        measure(args.lang, args.dataset, args.repeat)
        return
    subprocess.run([sys.executable, str(ROOT / 'tools/build.py'), '--lang', args.lang, '--ensure'], check=True)
    for dataset in (args.dataset,) if args.dataset else DATASETS:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker', '--lang', args.lang, '--dataset', dataset, '--repeat', str(args.repeat)], check=True)


if __name__ == '__main__':
    main()
