"""Fresh supervised outcome predictors on interleaved participants."""
import argparse,concurrent.futures,hashlib,json,math,pathlib,subprocess,sys,time
import torch
from scoped_care import ScopedModel,episodes,report_loss
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['scoped','global32','global128','transformer']


@torch.no_grad()
def validation(model,data):
    model.eval();num=den=0.
    for first in range(0,len(data['owner']),24):
        d={k:v[first:first+24] for k,v in data.items()}
        n=int(d['permission'].sum());num+=float(report_loss(model(d),d))*n;den+=n
    return num/den


def run(kind,seed):
    torch.set_num_threads(1);torch.manual_seed(920000+seed)
    model=ScopedModel(kind);opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
    valid=episodes(930001,256);tag=f'scope_{kind}_s{seed}_n1200';path=ROOT/'checkpoints'/(tag+'.pt')
    curve=[];best=float('inf');start=time.perf_counter();targets=0
    for step in range(1,1201):
        model.train();d=episodes(9400000+seed*10000+step)
        lr=.002*min(1.,step/50)*(.2+.8*(1+math.cos(math.pi*step/1200))/2)
        for group in opt.param_groups:group['lr']=lr
        loss=report_loss(model(d),d)
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        targets+=int(d['permission'].sum())
        if step%200==0:
            score=validation(model,valid)
            row=dict(step=step,loss=float(loss.detach()),validation=score,seconds=time.perf_counter()-start)
            curve.append(row);print(json.dumps(dict(tag=tag,**row)),flush=True)
            if score<best:
                best=score;torch.save(dict(config=model.config,model=model.state_dict(),step=step),path)
    saved=torch.load(path,weights_only=False)
    result=dict(tag=tag,kind=kind,seed=seed,parameters=sum(p.numel() for p in model.parameters()),
                best_step=saved['step'],validation=best,observed_training_targets=targets,
                wall_seconds=time.perf_counter()-start,curve=curve,
                checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='curve'}),flush=True)


def job(pair):
    kind,seed=pair
    with (ROOT/'results'/f'log_scope_{kind}_{seed}.txt').open('w') as out:
        code=subprocess.run([sys.executable,__file__,'--kind',kind,'--seed',str(seed)],stdout=out,stderr=subprocess.STDOUT).returncode
    print(kind,seed,code,flush=True)
    if code:raise RuntimeError(pair)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=KINDS);p.add_argument('--seed',type=int,default=0)
    args=p.parse_args()
    if args.kind:run(args.kind,args.seed)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(job,[(kind,seed) for seed in range(3) for kind in KINDS]))
