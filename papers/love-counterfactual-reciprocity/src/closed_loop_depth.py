"""Declared exploratory depth-three follow-up on all nine frozen predictors."""
import argparse
import concurrent.futures
import hashlib
import json
import pathlib
import subprocess
import sys
import time
import numpy as np
import torch
from evidence import EvidenceModel
from closed_loop import world,simulate

ROOT=pathlib.Path(__file__).resolve().parents[1]


def run(kind,seed):
    torch.set_num_threads(1)
    checkpoint=ROOT/'checkpoints'/f'closed_{kind}_s{seed}_n1200.pt'
    saved=torch.load(checkpoint,weights_only=False)
    model=EvidenceModel(**saved['config']);model.load_state_dict(saved['model']);model.eval()
    rows=[];arrays={};tick=time.perf_counter()
    for condition,count,world_seed,cost in [('standard',2048,7100001,.05),('expensive_queries',512,7100002,.5)]:
        w=world(world_seed,count,64)
        for mode in ['raw','coherent']:
            chunks={}
            for first in range(0,count,64):
                batch={k:v[first:first+64] for k,v in w.items()}
                output=simulate(batch,mode,model,query_cost=cost,neural_depth=3)
                for k,v in output.items():chunks.setdefault(k,[]).append(v)
            values={k:np.concatenate(v) for k,v in chunks.items()}
            metrics={k:dict(mean=float(v.mean()),se=float(v.std(ddof=1)/np.sqrt(count))) for k,v in values.items()}
            rows.append(dict(condition=condition,mode=mode,episodes=count,length=64,metrics=metrics))
            for k,v in values.items():arrays[f'{condition}__{mode}__{k}']=v
            print(json.dumps(dict(kind=kind,seed=seed,condition=condition,mode=mode,
                                  utility=metrics['utility']['mean'],harm=metrics['harm']['mean'],
                                  query=metrics['query']['mean'])),flush=True)
    tag=f'closed_depth_{kind}_{seed}'
    path=ROOT/'results'/(tag+'.npz');np.savez_compressed(path,**arrays)
    result=dict(kind=kind,seed=seed,neural_depth=3,rows=rows,wall_seconds=time.perf_counter()-tick,
                checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
                episode_arrays_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2))


def job(item):
    kind,seed=item
    with (ROOT/'results'/f'log_depth_{kind}_{seed}.txt').open('w') as out:
        p=subprocess.run([sys.executable,__file__,'--kind',kind,'--seed',str(seed)],stdout=out,stderr=subprocess.STDOUT)
    print(kind,seed,p.returncode,flush=True)
    if p.returncode:raise RuntimeError(item)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kind',choices=['evidence','evidence_sum','evidence_gru'])
    parser.add_argument('--seed',type=int,default=0)
    args=parser.parse_args()
    if args.kind:run(args.kind,args.seed)
    else:
        jobs=[(kind,seed) for seed in range(3) for kind in ['evidence','evidence_sum','evidence_gru']]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(job,jobs))
