"""Fixed-token-budget byte prediction with independent held-out contiguous splits."""
import argparse, hashlib, json, math, pathlib, time
import numpy as np
import torch
from torch.nn import functional as F
from model import LanguageModel
ROOT=pathlib.Path(__file__).resolve().parents[1]

@torch.no_grad()
def evaluate(model,data,context,batch,limit=0):
    model.eval(); starts=torch.arange(0,len(data)-context,context)
    if limit and len(starts)>limit: starts=starts[torch.linspace(0,len(starts)-1,limit).long()]
    total=0.; count=0
    for s in starts.split(batch):
        ix=s[:,None]+torch.arange(context)[None,:]
        logits=model(data[ix]); y=data[ix+1]
        total+=F.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='sum').item(); count+=y.numel()
    return total/count/math.log(2)

def run(args):
    torch.set_num_threads(1); torch.manual_seed(args.seed)
    raw=(ROOT/'data/shakespeare.txt').read_bytes(); data=torch.tensor(list(raw),dtype=torch.long)
    n=len(data); train=data[:int(.8*n)]; val=data[int(.8*n):int(.9*n)]; test=data[int(.9*n):]
    config=dict(kind=args.kind,width=args.width,layers=2,heads=4,window=args.window)
    model=LanguageModel(**config); opt=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=.01)
    # Separate RNG prevents parameter count from changing the minibatches.
    gen=torch.Generator().manual_seed(args.seed+100000)
    tag=f'{args.kind}_w{args.width}_win{args.window}_s{args.seed}_n{args.steps}_lr{args.lr}'
    path=ROOT/'checkpoints'/f'{tag}.pt'; records=[]; best=float('inf'); start=time.perf_counter(); train_seconds=0.
    for step in range(1,args.steps+1):
        model.train(); tick=time.perf_counter()
        ix=torch.randint(0,len(train)-args.context-1,(args.batch,),generator=gen)[:,None]+torch.arange(args.context)[None,:]
        lr=args.lr*min(1.,step/50)*(0.2+0.8*(1+math.cos(math.pi*step/args.steps))/2)
        for g in opt.param_groups: g['lr']=lr
        loss=F.cross_entropy(model(train[ix]).flatten(0,1),train[ix+1].flatten())
        if not torch.isfinite(loss): raise RuntimeError('Nonfinite loss')
        opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step()
        train_seconds+=time.perf_counter()-tick
        if step%args.eval_every==0 or step==args.steps:
            vb=evaluate(model,val,args.context,args.batch,128)
            row=dict(step=step,train_bpb=loss.item()/math.log(2),validation_bpb=vb,seconds=time.perf_counter()-start)
            records.append(row); print(json.dumps(dict(tag=tag,**row)),flush=True)
            if vb<best:
                best=vb; torch.save(dict(model=model.state_dict(),config=config,step=step,args=vars(args)),path)
    checkpoint=torch.load(path,weights_only=False); model.load_state_dict(checkpoint['model'])
    result=dict(tag=tag,args=vars(args),parameters=sum(p.numel() for p in model.parameters()),best_step=checkpoint['step'],validation_bpb=best,
                test_bpb=None if args.pilot else evaluate(model,test,args.context,args.batch),train_tokens=args.steps*args.batch*args.context,
                training_seconds=train_seconds,wall_seconds=time.perf_counter()-start,checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),curve=records)
    (ROOT/'results'/f'{tag}.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--kind',required=True,choices=['ridge','ridge_window','delta','gru','transformer'])
    p.add_argument('--seed',type=int,default=0); p.add_argument('--steps',type=int,default=800); p.add_argument('--context',type=int,default=96)
    p.add_argument('--batch',type=int,default=8); p.add_argument('--width',type=int,default=48); p.add_argument('--window',type=int,default=24)
    p.add_argument('--lr',type=float,default=.002); p.add_argument('--eval-every',type=int,default=200); p.add_argument('--pilot',action='store_true')
    run(p.parse_args())
