"""Calibrate each completed care fit; resume only matching checkpoint hashes."""
import argparse
import json
import pathlib
import time
from accountable_care import run

ROOT = pathlib.Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--wait', action='store_true', help='Wait up to one hour for running training jobs')
    args = parser.parse_args()
    deadline = time.monotonic()+3600
    for seed in range(3):
        for kind in ['evidence', 'evidence_sum', 'evidence_gru']:
            width = 28 if kind == 'evidence_gru' else 32
            fit = ROOT/'results'/f'care_{kind}_w{width}_s{seed}_n1200.json'
            while not fit.exists() and args.wait and time.monotonic() < deadline:
                time.sleep(5)
            if not fit.exists():
                raise FileNotFoundError(f'Complete evidence_suite.py first: {fit}')
            target = ROOT/'results'/f'accountable_{kind}_{seed}.json'
            if target.exists() and json.loads(target.read_text())['checkpoint_sha256'] == json.loads(fit.read_text())['checkpoint_sha256']:
                print('cached', kind, seed, flush=True)
                continue
            run(kind, seed)
