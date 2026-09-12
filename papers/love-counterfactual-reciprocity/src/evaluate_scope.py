"""Frozen-model evaluation, including deliberately wrong event addresses."""
import argparse,concurrent.futures,hashlib,json,pathlib,subprocess,sys,time
import numpy as np
import torch
from scoped_care import ScopedModel,episodes,metrics,bayes
ROOT=pathlib.Path(__file__).resolve().parents[1]
CONDITIONS=[('standard',1024,64,8,.1,0.),('many_people',512,64,32,.1,0.),
            ('long',512,256,8,.1,0.),('noisy',512,64,8,.3,0.),('wrong_addresses',512,64,8,.1,.15)]


@torch.no_grad()
def run(kind,seed=0):
    torch.set_num_threads(1);model=None;checkpoint=None
    if kind:
        checkpoint=ROOT/'checkpoints'/f'scope_{kind}_s{seed}_n1200.pt'
        saved=torch.load(checkpoint,weights_only=False);model=ScopedModel(kind)
        model.load_state_dict(saved['model']);model.eval()
    rows=[];arrays={};start=time.perf_counter()
    for name,count,length,people,noise,address_noise in CONDITIONS:
        data=episodes(9500001,count,length,people,noise,address_noise)
        modes=[kind] if kind else ['bayes','last','oracle','abstain']
        for mode in modes:
            chunks={}
            for first in range(0,count,24):
                d={k:v[first:first+24] for k,v in data.items()}
                if kind:p=model(d).sigmoid()
                elif mode in ('bayes','last'):p=bayes(d,last_only=mode=='last')
                elif mode=='oracle':p=d['truth']
                else:p=torch.full_like(d['truth'],.5)
                values=metrics(p,d,abstain=mode=='abstain')
                for key,value in values.items():chunks.setdefault(key,[]).append(value.numpy())
            values={k:np.concatenate(v) for k,v in chunks.items()}
            statistics={k:dict(mean=float(v.mean()),se=float(v.std(ddof=1)/len(v)**.5)) for k,v in values.items()}
            rows.append(dict(condition=name,mode=mode,episodes=count,length=length,people=people,metrics=statistics))
            for key,v in values.items():arrays[f'{name}__{mode}__{key}']=v
            print(json.dumps(dict(kind=kind,seed=seed,condition=name,mode=mode,
                                  utility=statistics['utility']['mean'],harm=statistics['harm']['mean'])),flush=True)
    probe=None
    if kind:
        d=episodes(9600001,batch=128,length=64)
        d['query_owner'].zero_()
        changed={k:v.clone() for k,v in d.items()}
        changed['report']=torch.where(changed['owner']!=0,-changed['report'],changed['report'])
        diffs=[]
        for first in range(0,128,24):
            a={k:v[first:first+24] for k,v in d.items()};b={k:v[first:first+24] for k,v in changed.items()}
            diffs.append((model(a).sigmoid()-model(b).sigmoid()).abs().numpy())
        difference=np.concatenate(diffs)
        probe=dict(mean_probability_difference=float(difference.mean()),maximum_probability_difference=float(difference.max()))
        arrays['interference']=difference
        if kind=='scoped':assert difference.max()==0
    tag=f'scope_eval_{kind}_{seed}' if kind else 'scope_eval_controls'
    npz=ROOT/'results'/(tag+'.npz');np.savez_compressed(npz,**arrays)
    out=dict(kind=kind,seed=seed,rows=rows,probe=probe,wall_seconds=time.perf_counter()-start,
             checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest() if checkpoint else None,
             arrays_sha256=hashlib.sha256(npz.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(out,indent=2))


def job(pair):
    kind,seed=pair
    command=[sys.executable,__file__,'--one']
    if kind:command+=['--kind',kind,'--seed',str(seed)]
    with (ROOT/'results'/f'log_scope_eval_{kind}_{seed}.txt').open('w') as out:
        code=subprocess.run(command,stdout=out,stderr=subprocess.STDOUT).returncode
    print(kind,seed,code,flush=True)
    if code:raise RuntimeError(pair)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=['scoped','global32','global128','transformer'])
    p.add_argument('--seed',type=int,default=0);p.add_argument('--one',action='store_true');a=p.parse_args()
    if a.one:run(a.kind,a.seed)
    else:
        from train_scope import KINDS
        # Complete fit result files appear only after checkpoint selection ends.
        jobs=[(None,0)]+[(kind,seed) for seed in range(3) for kind in KINDS]
        pending=list(jobs)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures=[]
            while pending:
                for pair in pending[:]:
                    kind,seed=pair
                    if kind is None or (ROOT/'results'/f'scope_{kind}_s{seed}_n1200.json').exists():
                        futures.append(pool.submit(job,pair));pending.remove(pair)
                if pending:time.sleep(5)
            for future in futures:future.result()
