"""Frozen policy evaluation on shared exogenous worlds and endogenous histories."""
import argparse
import hashlib
import json
import pathlib
import time
import numpy as np
import torch
from evidence import EvidenceModel
from closed_loop import world,simulate

ROOT=pathlib.Path(__file__).resolve().parents[1]
CONDITIONS=[('standard',2048,64,.04,.1,.05),
            ('fast_change',512,64,.15,.1,.05),
            ('noisy',512,64,.04,.3,.05),
            ('stable',512,64,0.,.1,.05),
            ('long',512,128,.04,.1,.05),
            ('expensive_queries',512,64,.04,.1,.5)]


def run(kind=None,seed=0):
    torch.set_num_threads(1)
    checkpoint=None
    if kind:
        checkpoint=ROOT/'checkpoints'/f'closed_{kind}_s{seed}_n1200.pt'
        saved=torch.load(checkpoint,weights_only=False)
        model=EvidenceModel(**saved['config'])
        model.load_state_dict(saved['model']);model.eval()
        modes=['raw','coherent','periodic'];tag=f'closed_eval_{kind}_{seed}'
    else:
        model=None;modes=['bayes2','bayes3','bayes_periodic','oracle','abstain'];tag='closed_eval_controls'
    arrays={};rows=[];tick=time.perf_counter()
    for name,count,length,hazard,noise,query_cost in CONDITIONS:
        w=world(7100001 if name=='standard' else 7100002,count,length,hazard,noise)
        full={}
        for mode in modes:
            chunks={}
            for first in range(0,count,128):
                batch={k:v[first:first+128] for k,v in w.items()}
                output=simulate(batch,mode,model,query_cost)
                for key,value in output.items():chunks.setdefault(key,[]).append(value)
            values={k:np.concatenate(v) for k,v in chunks.items()}
            full[mode]=values
            statistics={k:dict(mean=float(v.mean()),se=float(v.std(ddof=1)/np.sqrt(len(v)))) for k,v in values.items()}
            row=dict(condition=name,mode=mode,episodes=count,length=length,metrics=statistics)
            rows.append(row)
            for k,v in values.items():arrays[f'{name}__{mode}__{k}']=v
            print(json.dumps(dict(tag=tag,condition=name,mode=mode,
                                  utility=statistics['utility']['mean'],
                                  harm=statistics['harm']['mean'],
                                  query=statistics['query']['mean'])),flush=True)
        if kind:
            for metric in ['utility','harm','query','brier']:
                diff=full['coherent'][metric]-full['raw'][metric]
                arrays[f'{name}__paired__{metric}']=diff
    artifact=ROOT/'results'/(tag+'.npz');np.savez_compressed(artifact,**arrays)
    result=dict(kind=kind,seed=seed,rows=rows,wall_seconds=time.perf_counter()-tick,
                checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest() if checkpoint else None,
                episode_arrays_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kind',choices=['evidence','evidence_sum','evidence_gru'])
    parser.add_argument('--seed',type=int,default=0)
    args=parser.parse_args()
    run(args.kind,args.seed)
