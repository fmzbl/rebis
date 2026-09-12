"""Eighteen declared training runs, using the existing fixed-budget trainer."""
import argparse
import concurrent.futures
import pathlib
import subprocess
import sys
import train
from evidence import EvidenceModel

ROOT = pathlib.Path(__file__).resolve().parents[1]


def child(job):
    task, kind, seed = job
    log = ROOT/'results'/f'log_{task}_{kind}_{seed}.txt'
    with log.open('w') as out:
        result = subprocess.run([sys.executable, __file__, '--task', task, '--kind', kind,
                                 '--seed', str(seed)], stdout=out, stderr=subprocess.STDOUT)
    print(task, kind, seed, result.returncode, flush=True)
    if result.returncode:
        raise RuntimeError(str(job))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--task', choices=['language', 'care'])
    parser.add_argument('--kind', choices=['evidence', 'evidence_sum', 'evidence_gru'])
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    if args.task:
        args.width = (44 if args.task == 'language' else 28) if args.kind == 'evidence_gru' else (48 if args.task == 'language' else 32)
        args.steps = 1800 if args.task == 'language' else 1200
        args.length = 128 if args.task == 'language' else 64
        args.batch = 12 if args.task == 'language' else 32
        args.lr = .002
        train.Model = EvidenceModel
        train.run(args)
    else:
        jobs = [(task, kind, seed) for seed in range(3)
                for kind in ['evidence', 'evidence_sum', 'evidence_gru']
                for task in ['care', 'language']]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(child, jobs))
