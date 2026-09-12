"""Resume evaluation after corresponding fits complete; no test-based selection."""
import argparse
import json
import pathlib
import time
from evaluate_closed_loop import run

ROOT=pathlib.Path(__file__).resolve().parents[1]

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--wait',action='store_true')
    args=parser.parse_args()
    deadline=time.monotonic()+3600
    if not (ROOT/'results/closed_eval_controls.json').exists():run()
    for seed in range(3):
        for kind in ['evidence','evidence_sum','evidence_gru']:
            fit=ROOT/'results'/f'closed_{kind}_s{seed}_n1200.json'
            while args.wait and not fit.exists() and time.monotonic()<deadline:time.sleep(5)
            if not fit.exists():raise FileNotFoundError(fit)
            target=ROOT/'results'/f'closed_eval_{kind}_{seed}.json'
            if target.exists() and json.loads(target.read_text())['checkpoint_sha256']==json.loads(fit.read_text())['checkpoint_sha256']:
                print('cached',kind,seed,flush=True);continue
            run(kind,seed)
