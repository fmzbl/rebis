"""Fresh fixed-budget language fits; checkpoint choice sees validation only."""
import argparse,concurrent.futures,hashlib,json,math,pathlib,subprocess,sys,time
import torch
from torch.nn import functional as F
from commitment import CommitmentModel
from train import bytes_data,text_score
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['full','diagonal','scalar','gru','transformer']


def run(kind,seed):
    torch.set_num_threads(1);torch.manual_seed(810000+seed)
    for record in json.loads((ROOT/'data/manifest.json').read_text())['splits']:
        assert hashlib.sha256((ROOT/'data'/(record['split']+'.bin')).read_bytes()).hexdigest()==record['bytes_sha256']
    model=CommitmentModel(kind,44 if kind=='gru' else 48)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
    gen=torch.Generator().manual_seed(820000+seed)
    train=bytes_data('train');valid=bytes_data('validation')
    tag=f'commitment_{kind}_s{seed}_n1800';path=ROOT/'checkpoints'/(tag+'.pt')
    best=float('inf');curve=[];start=time.perf_counter();train_seconds=0
    for step in range(1,1801):
        model.train();tick=time.perf_counter()
        lr=.002*min(1.,step/50)*(.2+.8*(1+math.cos(math.pi*step/1800))/2)
        for group in opt.param_groups:group['lr']=lr
        ix=torch.randint(len(train)-129,(12,),generator=gen)[:,None]+torch.arange(128)[None,:]
        loss=F.cross_entropy(model(train[ix]).flatten(0,1),train[ix+1].flatten())
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite objective')
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        train_seconds+=time.perf_counter()-tick
        if step%200==0:
            score=text_score(model,valid,length=128,batch=12,windows=256)
            row=dict(step=step,loss=loss.item(),validation=score,seconds=time.perf_counter()-start)
            curve.append(row);print(json.dumps(dict(tag=tag,**row)),flush=True)
            if score<best:
                best=score;torch.save(dict(model=model.state_dict(),config=model.config,step=step),path)
    saved=torch.load(path,weights_only=False);model.load_state_dict(saved['model']);model.eval()
    result=dict(tag=tag,kind=kind,seed=seed,config=model.config,
                parameters=sum(p.numel() for p in model.parameters()),
                best_step=saved['step'],validation_bpb=best,
                test_bpb=text_score(model,bytes_data('test'),windows=512),
                training_bytes=1800*12*128,training_seconds=train_seconds,
                wall_seconds=time.perf_counter()-start,curve=curve,
                checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='curve'}),flush=True)


def job(pair):
    kind,seed=pair
    with (ROOT/'results'/f'log_commitment_{kind}_{seed}.txt').open('w') as out:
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
