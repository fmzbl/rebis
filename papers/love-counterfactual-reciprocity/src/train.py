"""Independent fixed-budget runs for text prediction and observed outcome prediction."""
import argparse, hashlib, json, math, pathlib, time
import numpy as np
import torch
from torch.nn import functional as F
from model import Model
from care import episodes,predictive_loss,policy_metrics,bayes
ROOT=pathlib.Path(__file__).resolve().parents[1]

def bytes_data(split):
    a=np.frombuffer((ROOT/'data'/f'{split}.bin').read_bytes(),dtype=np.uint8).copy()
    return torch.from_numpy(a).long()

@torch.no_grad()
def text_score(model,data,length=128,batch=12,windows=256):
    model.eval(); starts=torch.arange(0,len(data)-length,length)
    if windows<len(starts): starts=starts[torch.linspace(0,len(starts)-1,windows).long()]
    loss=0.; n=0
    for ss in starts.split(batch):
        ix=ss[:,None]+torch.arange(length)[None,:]
        loss+=F.cross_entropy(model(data[ix]).flatten(0,1),data[ix+1].flatten(),reduction='sum').item()
        n+=ix.numel()
    return loss/n/math.log(2)

@torch.no_grad()
def care_score(model,seed=900001,batch=256,length=64):
    model.eval(); data=episodes(seed,batch,length); losses=[]
    for i in range(0,batch,32):
        chunk={k:v[i:i+32] for k,v in data.items()}
        losses.append(predictive_loss(model(chunk['x']),chunk).item())
    return float(np.mean(losses))

@torch.no_grad()
def evaluate_care(model):
    rows=[]
    conditions=[('standard',64,.04,.1),('long',256,.04,.1),('fast_change',64,.15,.1),('noisy',64,.04,.3),('stable',64,0.,.1)]
    for name,length,hazard,noise in conditions:
        for seed in range(8):
            data=episodes(800000+seed,64,length,hazard,noise)
            p=model(data['x']).sigmoid()
            row=dict(condition=name,seed=seed,**policy_metrics(p,data)); rows.append(row)
    return rows

def run(args):
    torch.set_num_threads(1); torch.manual_seed(args.seed)
    model=Model(args.kind,args.task,args.width)
    opt=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=.01)
    gen=torch.Generator().manual_seed(100000+args.seed)
    if args.task=='language': train=bytes_data('train'); valid=bytes_data('validation')
    tag=f'{args.task}_{args.kind}_w{args.width}_s{args.seed}_n{args.steps}'
    path=ROOT/'checkpoints'/f'{tag}.pt'; curve=[]; best=float('inf'); start=time.perf_counter(); train_seconds=0
    for step in range(1,args.steps+1):
        model.train(); tick=time.perf_counter()
        lr=args.lr*min(1.,step/50)*(.2+.8*(1+math.cos(math.pi*step/args.steps))/2)
        for group in opt.param_groups: group['lr']=lr
        if args.task=='language':
            ix=torch.randint(len(train)-args.length-1,(args.batch,),generator=gen)[:,None]+torch.arange(args.length)[None,:]
            loss=F.cross_entropy(model(train[ix]).flatten(0,1),train[ix+1].flatten())
        else:
            data=episodes(args.seed*100000+step,args.batch,args.length)
            loss=predictive_loss(model(data['x']),data)
        if not torch.isfinite(loss): raise RuntimeError('Nonfinite loss')
        opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step()
        train_seconds+=time.perf_counter()-tick
        if step%200==0 or step==args.steps:
            score=text_score(model,valid,length=args.length,batch=args.batch) if args.task=='language' else care_score(model)
            row=dict(step=step,loss=loss.item(),validation=score,seconds=time.perf_counter()-start)
            curve.append(row); print(json.dumps(dict(tag=tag,**row)),flush=True)
            if score<best:
                best=score; torch.save(dict(model=model.state_dict(),config=model.config,args=vars(args),step=step),path)
    saved=torch.load(path,weights_only=False); model.load_state_dict(saved['model']); model.eval()
    result=dict(tag=tag,args=vars(args),parameters=sum(p.numel() for p in model.parameters()),used_parameters=model.parameters_used(),best_step=saved['step'],validation=best,curve=curve,training_seconds=train_seconds,wall_seconds=time.perf_counter()-start,checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    if args.task=='language':
        test=bytes_data('test'); result['test_bpb']=text_score(model,test,length=args.length,batch=args.batch,windows=512)
        if args.kind in ['exchange','reflection']:
            model.ablate_exchange(); result['exchange_disabled_validation_bpb']=text_score(model,valid,length=args.length,batch=args.batch)
        if args.kind=='protected':
            model.ablate_protection(); result['protection_disabled_validation_bpb']=text_score(model,valid,length=args.length,batch=args.batch)
    else:
        result['evaluation']=evaluate_care(model)
        if args.kind in ['exchange','reflection']:
            model.ablate_exchange(); result['disabled_exchange_evaluation']=evaluate_care(model)
        if args.kind=='protected':
            model.ablate_protection(); result['disabled_protection_evaluation']=evaluate_care(model)
    (ROOT/'results'/f'{tag}.json').write_text(json.dumps(result,indent=2)); print(json.dumps({k:v for k,v in result.items() if k not in ['curve','evaluation','disabled_exchange_evaluation']}),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--task',choices=['language','care'],required=True)
    p.add_argument('--kind',choices=['exchange','independent','reflection','gru','transformer','protected','unprotected'],required=True)
    p.add_argument('--width',type=int,default=48); p.add_argument('--seed',type=int,default=0); p.add_argument('--steps',type=int,default=1800)
    p.add_argument('--batch',type=int,default=12); p.add_argument('--length',type=int,default=128); p.add_argument('--lr',type=float,default=.002)
    run(p.parse_args())
