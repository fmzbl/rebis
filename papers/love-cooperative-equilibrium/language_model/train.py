"""Train and evaluate complete byte models; deterministic contiguous held-out splits."""
import argparse
import hashlib
import json
import math
import platform
import time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from model import build, generate

ROOT=Path(__file__).resolve().parent


def data():
    raw=(ROOT/'input.txt').read_bytes()
    expected=json.loads((ROOT/'data.json').read_text())['sha256']
    assert hashlib.sha256(raw).hexdigest()==expected
    ids=torch.tensor(list(raw),dtype=torch.long)
    n=len(ids); a=int(.8*n);b=int(.9*n)
    return ids[:a],ids[a:b],ids[b:]


@torch.no_grad()
def evaluate(model,ids,length=64,limit=None):
    model.eval();total=0.;correct=0;count=0
    starts=list(range(0,len(ids)-length,length))
    if limit is not None:starts=starts[:limit]
    for i in range(0,len(starts),32):
        offsets=torch.tensor(starts[i:i+32])[:,None]+torch.arange(length+1)[None,:]
        batch=ids[offsets];x,y=batch[:,:-1],batch[:,1:]
        logits,_,_=model(x)
        total+=F.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='sum').item()
        correct+=(logits.argmax(-1)==y).sum().item();count+=y.numel()
    return dict(nll=total/count,bits_per_byte=total/count/math.log(2),accuracy=correct/count,tokens=count)


@torch.no_grad()
def diagnostics(model,ids):
    x=ids[:64].unsqueeze(0)
    full,_,stats=model(x,record=True)
    future=x.clone();future[:,32:]=(future[:,32:]+37)%256
    changed,_,_=model(future)
    result=dict(causal_max_error=(full[:,:32]-changed[:,:32]).abs().max().item(),layers=stats)
    if model.__class__.__name__=='LoveLM':
        first,state,_=model(x[:,:29]);second,_,_=model(x[:,29:],state)
        result['streaming_max_error']=(torch.cat([first,second],1)-full).abs().max().item()
        result['recurrent_state_elements']=sum(t.numel() for s in state for t in s.values() if isinstance(t,torch.Tensor))
    return result


def run(method,seed,steps,batch,length):
    torch.set_num_threads(1);torch.manual_seed(21000+seed)
    train,val,test=data();model=build(method)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
    generator=torch.Generator().manual_seed(51000+seed)
    history=[];start=time.perf_counter()
    for step in range(steps):
        model.train()
        offsets=torch.randint(0,len(train)-length-1,(batch,),generator=generator)
        xy=train[offsets[:,None]+torch.arange(length+1)[None,:]]
        logits,_,_=model(xy[:,:-1]);loss=F.cross_entropy(logits.flatten(0,1),xy[:,1:].flatten())
        optimizer.zero_grad();loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        optimizer.step()
        if (step+1)%100==0 or step==0 or step+1==steps:
            row=dict(step=step+1,train_nll=loss.item(),grad_norm=float(norm),seconds=time.perf_counter()-start)
            history.append(row);print(json.dumps(dict(method=method,seed=seed,**row)),flush=True)
    elapsed=time.perf_counter()-start
    result=dict(method=method,seed=seed,steps=steps,batch=batch,length=length,training_tokens=steps*batch*length,
                parameters=sum(p.numel() for p in model.parameters()),training_seconds=elapsed,history=history,
                validation=evaluate(model,val),test=evaluate(model,test),test_128=evaluate(model,test,128),
                diagnostics=diagnostics(model,val),sample=generate(model,length=160))
    path=ROOT/'runs';path.mkdir(exist_ok=True)
    torch.save(dict(method=method,config=model.config,state_dict=model.state_dict(),seed=seed,steps=steps),path/f'{method}-{seed}.pt')
    (path/f'{method}-{seed}.json').write_text(json.dumps(result,indent=2)+'\n')
    print('FINISHED',json.dumps({k:result[k] for k in ['method','seed','validation','test','test_128','diagnostics']}),flush=True)
    return result


def summarize():
    from scipy.stats import t
    runs=[json.loads(p.read_text()) for p in sorted((ROOT/'runs').glob('*.json'))]
    summary={}
    for method in sorted({r['method'] for r in runs}):
        rows=[r for r in runs if r['method']==method]
        summary[method]={}
        for split in ['validation','test','test_128']:
            values=np.array([r[split]['bits_per_byte'] for r in rows])
            summary[method][split]=dict(mean=float(values.mean()),n=len(values),
                ci95_half=float(t.ppf(.975,len(values)-1)*values.std(ddof=1)/np.sqrt(len(values))) if len(values)>1 else None)
    artifact=dict(runs=runs,summary=summary,environment=dict(python=platform.python_version(),torch=torch.__version__,numpy=np.__version__),
                  source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['model.py','train.py','care_experiment.py']})
    train,val,test=data()
    probabilities=(torch.bincount(train,minlength=256).double()+1)/(len(train)+256)
    artifact['unigram_test_bits_per_byte']=float(-probabilities[test[1:111489]].log2().mean())
    (ROOT/'results.json').write_text(json.dumps(artifact,indent=2)+'\n')
    write_paper_outputs(artifact)
    print(json.dumps(summary,indent=2))


def write_paper_outputs(result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    names={'delta':'Delta control','care':'Line care','routed':'Routed care','transformer':'Transformer'}
    methods=[n for n in names if n in result['summary']]
    lines=[r'\begin{table}[htbp]',r'\centering\small',r'\begin{tabular}{lrrrr}',r'\toprule',
           r'Method & Seeds & Validation & Test, 64 & Test, 128\\',r'\midrule']
    for method in methods:
        s=result['summary'][method]
        cells=[]
        for split in ['validation','test','test_128']:
            v=s[split];cells.append(f"${v['mean']:.4f}"+(f"\\pm{v['ci95_half']:.4f}" if v['ci95_half'] is not None else '')+'$')
        lines.append(names[method]+' & '+str(s['test']['n'])+' & '+' & '.join(cells)+r'\\')
    lines += [r'\bottomrule',r'\end{tabular}',r'\caption{Complete byte language models: bits per byte, lower is better. Intervals are Student-$t$ 95\% intervals over training seeds on fixed held-out bytes. Test columns use 64- and 128-byte windows.}',r'\label{tab:lm}',r'\end{table}']
    (ROOT/'lm_table.tex').write_text('\n'.join(lines)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(10,3.8),layout='constrained')
    means=[result['summary'][n]['test']['mean'] for n in methods]
    error=[result['summary'][n]['test']['ci95_half'] or 0 for n in methods]
    colors=['#888888','#cf9d3d','#286889','#677294']
    axes[0].bar([names[n] for n in methods],means,yerr=error,capsize=3,color=colors[:len(methods)])
    axes[0].set_ylabel('Held-out text: bits per byte');axes[0].set_ylim(0,max(means)+max(error)+.3)
    care=json.loads((ROOT/'care_results.json').read_text())['compatible_learning']['summary']
    order=['delta','damped','care','routed']
    axes[1].bar(['Delta','Half step','Line care','Routed care'],[care[n]['heldout_isotropic_query_loss'] for n in order],color=['#888888','#aaaaaa','#cf9d3d','#286889'])
    axes[1].set_ylabel('Compatible-learning expected query loss')
    for ax in axes:ax.tick_params(axis='x',labelsize=8)
    fig.savefig(ROOT/'learning.pdf');plt.close(fig)


def audit():
    """Replay final checkpoints and inspect both branch use and promise violations."""
    import copy
    torch.set_num_threads(1);_,val,test=data()
    paths=sorted((ROOT/'runs').glob('*.json'))
    assert len(paths)==12, 'the full audit expects four methods and three seeds'
    rows=[]
    for path in paths:
        record=json.loads(path.read_text())
        saved=torch.load(path.with_suffix('.pt'),map_location='cpu',weights_only=True)
        model=build(saved['method']).eval();model.load_state_dict(saved['state_dict'])
        replay=evaluate(model,test)
        error=abs(replay['nll']-record['test']['nll']);assert error<1e-7
        with torch.no_grad():_,_,info=model(val[:1024].reshape(16,64),record=True)
        if saved['method'] in ['care','routed']:
            assert max(s['max_violation'] for s in info)<5e-6
        rows.append(dict(method=saved['method'],seed=saved['seed'],test_replay_nll_error=error,promise_diagnostics=info))
    saved=torch.load(ROOT/'runs'/'routed-0.pt',map_location='cpu',weights_only=True)
    base=build('routed').eval();base.load_state_dict(saved['state_dict'])
    interventions={}
    for mode in ['intact','without_committed_read','without_transient_read','without_hard_bound']:
        model=copy.deepcopy(base)
        with torch.no_grad():
            for block in model.blocks:
                if mode=='without_hard_bound':block.budget=1e9
                elif mode!='intact':
                    start=0 if mode=='without_committed_read' else block.d
                    columns=torch.cat([torch.arange(h*2*block.d+start,h*2*block.d+start+block.d) for h in range(block.heads)])
                    block.readout.weight[:,columns]=0
        interventions[mode]=evaluate(model,val,limit=64)
    result=dict(checkpoints=rows,interventions=dict(checkpoint='routed-0',split='first 4096 validation targets',results=interventions))
    (ROOT/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--method',choices=['care','routed','delta','damped','transformer'],default='care')
    p.add_argument('--seed',type=int,default=0);p.add_argument('--steps',type=int,default=600)
    p.add_argument('--batch',type=int,default=16);p.add_argument('--length',type=int,default=64)
    p.add_argument('--summarize',action='store_true');p.add_argument('--audit',action='store_true');args=p.parse_args()
    if args.summarize:summarize()
    elif args.audit:audit()
    else:run(args.method,args.seed,args.steps,args.batch,args.length)
