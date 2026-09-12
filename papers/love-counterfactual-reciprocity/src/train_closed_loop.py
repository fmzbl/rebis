"""Observed-feedback fitting with a mixture of fixed and self-generated replay."""
import argparse
import concurrent.futures
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time
import torch
from evidence import EvidenceModel
from closed_loop import world,random_data,simulate,report_loss

ROOT=pathlib.Path(__file__).resolve().parents[1]


@torch.no_grad()
def validate(model,data):
    model.eval();total=0.;n=0
    for first in range(0,len(data['x']),32):
        chunk={k:v[first:first+32] for k,v in data.items()}
        count=chunk['observed'].sum().item()
        total+=report_loss(model,chunk).item()*count;n+=count
    return total/n


def run(kind,seed):
    torch.set_num_threads(1);torch.manual_seed(seed)
    width=28 if kind=='evidence_gru' else 32
    model=EvidenceModel(kind,'care',width)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
    fixed=random_data(world(5100000+seed,1024,64),5200000+seed)
    valid=random_data(world(6100000,512,64),6200000)
    generator=torch.Generator().manual_seed(5300000+seed)
    replay=None;curve=[];best=float('inf');observed_targets=0;collections=[];start=time.perf_counter()
    tag=f'closed_{kind}_s{seed}_n1200'
    path=ROOT/'checkpoints'/(tag+'.pt')
    for step in range(1,1201):
        model.train()
        if replay is None:
            ix=torch.randint(len(fixed['x']),(32,),generator=generator)
            batch={k:v[ix] for k,v in fixed.items()}
        else:
            fi=torch.randint(len(fixed['x']),(16,),generator=generator)
            ri=torch.randint(len(replay['x']),(16,),generator=generator)
            batch={k:torch.cat((fixed[k][fi],replay[k][ri]),0) for k in fixed}
        observed_targets+=batch['observed'].sum().item()
        lr=.002*min(1.,step/50)*(.2+.8*(1+math.cos(math.pi*step/1200))/2)
        for group in opt.param_groups:group['lr']=lr
        loss=report_loss(model,batch)
        assert torch.isfinite(loss)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        if step%200==0:
            score=validate(model,valid)
            row=dict(step=step,loss=loss.item(),validation=score,seconds=time.perf_counter()-start)
            curve.append(row);print(json.dumps(dict(tag=tag,**row)),flush=True)
            if score<best:
                best=score
                torch.save(dict(model=model.state_dict(),config=model.config,step=step),path)
            if step<1200:
                sample=simulate(world(5400000+seed*10000+step,256,64),'coherent',model,
                                explore=.25,explore_seed=5500000+seed*10000+step,keep_data=True)
                new=sample.pop('data')
                replay=new if replay is None else {k:torch.cat((replay[k],new[k]),0)[-1024:] for k in new}
                collections.append(dict(step=step,observations=int(new['observed'].sum()),
                                        utility=float(sample['utility'].mean()),query_rate=float(sample['query'].mean())))
    saved=torch.load(path,weights_only=False)
    result=dict(tag=tag,kind=kind,seed=seed,config=model.config,parameters=model.parameters_used(),
                steps=1200,best_step=saved['step'],validation=best,
                observed_training_targets=observed_targets,curve=curve,collections=collections,
                wall_seconds=time.perf_counter()-start,checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k not in ['curve','collections']}),flush=True)


def job(args):
    kind,seed=args
    with (ROOT/'results'/f'log_closed_{kind}_{seed}.txt').open('w') as out:
        p=subprocess.run([sys.executable,__file__,'--kind',kind,'--seed',str(seed)],stdout=out,stderr=subprocess.STDOUT)
    print(kind,seed,p.returncode,flush=True)
    if p.returncode:raise RuntimeError(args)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kind',choices=['evidence','evidence_sum','evidence_gru'])
    parser.add_argument('--seed',type=int,default=0)
    args=parser.parse_args()
    if args.kind:
        run(args.kind,args.seed)
    else:
        jobs=[(kind,seed) for seed in range(3) for kind in ['evidence','evidence_sum','evidence_gru']]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(job,jobs))
