"""Thirty fresh models, declared budgets, validation-only checkpoint selection."""
import argparse,concurrent.futures,fcntl,hashlib,json,math,pathlib,subprocess,sys,time
import torch
from mediation import MediationModel,objective,target_loss
from train import bytes_data
from care import episodes
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['bayes','uniform','learned','gru','transformer']


@torch.no_grad()
def score(model,data,windows=256,length=128,mode=None):
    model.eval();total=0.;count=0
    if model.task=='language':
        starts=torch.arange(0,len(data)-length,length)
        if windows<len(starts):starts=starts[torch.linspace(0,len(starts)-1,windows).long()]
        for ss in starts.split(12):
            ix=ss[:,None]+torch.arange(length)[None,:]
            total+=float(target_loss(model(data[ix],mode=mode),data[ix+1],'language'))*ix.numel();count+=ix.numel()
        return total/count/math.log(2)
    for first in range(0,len(data['x']),24):
        d={k:v[first:first+24] for k,v in data.items()};n=d['next_report'].numel()
        total+=float(target_loss(model(d['x'],mode=mode),d,'care'))*n;count+=n
    return total/count


def fit(kind,task,seed):
    torch.set_num_threads(1);torch.manual_seed(11000000+seed)
    model=MediationModel(kind,task);opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
    total=1200 if task=='language' else 1000
    if task=='language':
        for r in json.loads((ROOT/'data/manifest.json').read_text())['splits']:
            assert hashlib.sha256((ROOT/'data'/(r['split']+'.bin')).read_bytes()).hexdigest()==r['bytes_sha256']
        train=bytes_data('train');valid=bytes_data('validation');gen=torch.Generator().manual_seed(11100000+seed)
    else:valid=episodes(11200001,256,64)
    tag=f'mediation_{task}_{kind}_s{seed}_n{total}';p=ROOT/'checkpoints'/(tag+'.pt')
    best=float('inf');curve=[];start=time.perf_counter()
    for step in range(1,total+1):
        model.train();lr=.002*min(1.,step/50)*(.2+.8*(1+math.cos(math.pi*step/total))/2)
        for group in opt.param_groups:group['lr']=lr
        if task=='language':
            ix=torch.randint(len(train)-129,(12,),generator=gen)[:,None]+torch.arange(128)[None,:]
            x,target=train[ix],train[ix+1]
        else:target=episodes(11300000+seed*10000+step,24,64);x=target['x']
        loss=objective(model,x,target)
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        if step%200==0:
            val=score(model,valid);row=dict(step=step,loss=float(loss.detach()),validation=val,seconds=time.perf_counter()-start)
            curve.append(row);print(json.dumps(dict(tag=tag,**row)),flush=True)
            if val<best:best=val;torch.save(dict(config=model.config,model=model.state_dict(),step=step),p)
    saved=torch.load(p,weights_only=False)
    result=dict(tag=tag,kind=kind,task=task,seed=seed,parameters=sum(p.numel() for p in model.parameters()),
                used_parameters=sum(p.numel() for name,p in model.named_parameters() if kind=='learned' or not name.startswith('gate.')),
                best_step=saved['step'],validation=best,training_targets=total*1536,curve=curve,wall_seconds=time.perf_counter()-start,
                checkpoint_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='curve'}),flush=True)


def run(kind,task,seed):
    total=1200 if task=='language' else 1000
    tag=f'mediation_{task}_{kind}_s{seed}_n{total}'
    with open('/tmp/rebis-'+tag+'.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        result=ROOT/'results'/(tag+'.json')
        if result.exists():
            r=json.loads(result.read_text())
            assert hashlib.sha256((ROOT/'checkpoints'/(tag+'.pt')).read_bytes()).hexdigest()==r['checkpoint_sha256']
            print('Retained completed fit',tag,flush=True);return
        fit(kind,task,seed)


def job(pair):
    kind,task,seed=pair
    with (ROOT/'results'/f'log_mediation_{task}_{kind}_{seed}.txt').open('w') as log:
        code=subprocess.run([sys.executable,__file__,'--kind',kind,'--task',task,'--seed',str(seed)],stdout=log,stderr=subprocess.STDOUT).returncode
    print(kind,task,seed,code,flush=True)
    if code:raise RuntimeError(pair)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=KINDS);p.add_argument('--task',choices=['language','care']);p.add_argument('--seed',type=int,default=0);p.add_argument('--cohort-seed',type=int);a=p.parse_args()
    if a.kind:run(a.kind,a.task,a.seed)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(job,[(kind,task,seed) for seed in (range(3) if a.cohort_seed is None else [a.cohort_seed]) for task in ['language','care'] for kind in KINDS]))
