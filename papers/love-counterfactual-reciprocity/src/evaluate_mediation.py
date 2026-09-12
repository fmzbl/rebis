"""Frozen comparisons, branch ablations, per-world arrays and mixture bounds."""
import argparse,concurrent.futures,hashlib,json,math,pathlib,subprocess,sys,time
import numpy as np
import torch
from mediation import MediationModel,weights,coalition
from care import episodes,bayes
from train import bytes_data
ROOT=pathlib.Path(__file__).resolve().parents[1]
CONDITIONS=[('standard',1024,64,.04,.1),('long',512,256,.04,.1),
            ('fast_change',512,64,.15,.1),('noisy',512,64,.04,.3),('stable',512,64,0.,.1)]


def care_arrays(p,d,truth_p=None):
    score=(2*p-1-.5*d['cost']).masked_fill(~d['permission'],-torch.inf)
    best,ix=score.max(-1);help=best>0
    truth=d['truth'].gather(-1,ix[...,None]).squeeze(-1)
    cost=d['cost'].gather(-1,ix[...,None]).squeeze(-1)*help
    benefit=(2*truth-1)*help;harm=(truth==0)&help
    q=.1+.8*p.gather(-1,d['next_action'][...,None]).squeeze(-1)
    ll=torch.where(d['next_report']>0,q.log(),torch.log1p(-q))
    result=dict(utility=(benefit-.5*cost).mean(1),benefit=benefit.mean(1),cost=cost.mean(1),
                harm=harm.float().mean(1),help=help.float().mean(1),brier=(p-d['truth']).square().mean((1,2)),report_nll=-ll.mean(1))
    if truth_p is not None:
        expected=2*truth_p-1-.5*d['cost']
        optimum=expected.masked_fill(~d['permission'],-torch.inf).max(-1).values.clamp_min(0)
        actual=expected.gather(-1,ix[...,None]).squeeze(-1)*help
        regret=optimum-actual;bound=4*(p-truth_p).abs().max(-1).values
        assert regret.min()>-1e-6 and (regret-bound).max()<1e-6
        result.update(conditional_regret=regret.mean(1),conditional_regret_bound=bound.mean(1))
    return result


def predictions(model,x):
    e,g=model.experts(x);result={}
    if not model.dual:return {model.kind:e[:,:,0]},e,None
    modes=['bayes','uniform']+(['learned'] if model.kind=='learned' else [])
    bayes_weight=None
    for mode in modes:
        w=weights(e,x,model.task,mode,g);result[mode]=model.combine(e,w)
        if mode=='bayes':bayes_weight=w
    proposals=coalition(e,model.task)
    cw=weights(proposals,x,model.task,'bayes')
    result['coalition']=model.combine(proposals,cw)
    result.update(branch0=e[:,:,0],branch1=e[:,:,1])
    return result,e,bayes_weight


def summarize(arrays,prefix):
    return {key[len(prefix):]:dict(mean=float(v.mean()),episode_se=float(v.std(ddof=1)/len(v)**.5))
            for key,v in arrays.items() if key.startswith(prefix)}


@torch.no_grad()
def run(kind,task,seed):
    torch.set_num_threads(1);total=1200 if task=='language' else 1000
    cp=ROOT/'checkpoints'/f'mediation_{task}_{kind}_s{seed}_n{total}.pt'
    model=MediationModel(kind,task);model.load_state_dict(torch.load(cp,weights_only=False)['model']);model.eval()
    arrays={};rows=[];bounds=[];start=time.perf_counter()
    conditions=[(f'bytes{n}',512,n,None,None) for n in [128,512]] if task=='language' else CONDITIONS
    for name,count,length,hazard,noise in conditions:
        chunks={}
        if task=='language':
            corpus=bytes_data('test');starts=torch.arange(0,len(corpus)-length,length)
            starts=starts[torch.linspace(0,len(starts)-1,count).long()]
            source=[(corpus[s[:,None]+torch.arange(length)],corpus[s[:,None]+torch.arange(length)+1]) for s in starts.split(12)]
        else:
            data=episodes(11500001,count,length,hazard,noise)
            source=[]
            for first in range(0,count,24):
                d={k:v[first:first+24] for k,v in data.items()};source.append((d['x'],d))
        for x,target in source:
            modes,e,w=predictions(model,x)
            truth_p=bayes(target,hazard,noise) if task=='care' else None
            for mode,p in modes.items():
                if task=='language':vals={'bpb':-p.gather(-1,target[...,None]).squeeze(-1).mean(1)/math.log(2)}
                else:vals=care_arrays(p,target,truth_p)
                for metric,v in vals.items():chunks.setdefault(f'{name}__{mode}__{metric}',[]).append(v.numpy())
            if model.dual:
                if task=='language':
                    ell=e.gather(-1,target[:,:,None,None].expand(-1,-1,2,1)).squeeze(-1)
                    mixll=modes['bayes'].gather(-1,target[...,None]).squeeze(-1)
                    diversity=(e[:,:,0].exp()-e[:,:,1].exp()).abs().sum(-1)*.5
                else:
                    q=.1+.8*e.gather(-1,target['next_action'][:,:,None,None].expand(-1,-1,2,1)).squeeze(-1)
                    ell=torch.where(target['next_report'][:,:,None]>0,q.log(),torch.log1p(-q))
                    qmix=.1+.8*modes['bayes'].gather(-1,target['next_action'][...,None]).squeeze(-1)
                    mixll=torch.where(target['next_report']>0,qmix.log(),torch.log1p(-qmix))
                    diversity=(e[:,:,0]-e[:,:,1]).abs().mean(-1)
                total_expert=ell.double().sum(1);total_mix=mixll.double().sum(1)
                identity=(total_mix-torch.logsumexp(total_expert-math.log(2),-1)).abs()
                excess=-total_mix+total_expert.max(-1).values
                assert identity.max()<.005 and excess.max()<math.log(2)+.005
                for metric,v in dict(identity_error=identity,excess_nats=excess,diversity=diversity.mean(1),max_weight=w.exp().max(-1).values.mean(1)).items():
                    chunks.setdefault(f'{name}__diagnostic__{metric}',[]).append(v.numpy())
                third=torch.logsumexp(ell,2)-math.log(2)
                candidates=torch.cat((ell,third[...,None]),2).double().sum(1)
                if task=='language':cll=modes['coalition'].gather(-1,target[...,None]).squeeze(-1)
                else:
                    cq=.1+.8*modes['coalition'].gather(-1,target['next_action'][...,None]).squeeze(-1)
                    cll=torch.where(target['next_report']>0,cq.log(),torch.log1p(-cq))
                error=(cll.double().sum(1)-torch.logsumexp(candidates-math.log(3),-1)).abs()
                excess=-cll.double().sum(1)+candidates.max(-1).values
                assert error.max()<.005 and excess.max()<math.log(3)+.005
                for metric,v in dict(coalition_identity=error,coalition_excess=excess).items():chunks.setdefault(f'{name}__diagnostic__{metric}',[]).append(v.numpy())
        values={k:np.concatenate(v) for k,v in chunks.items()};arrays.update(values)
        for mode in modes:rows.append(dict(condition=name,mode=mode,metrics=summarize(values,f'{name}__{mode}__')))
        if model.dual:bounds.append(dict(condition=name,identity_error=float(values[f'{name}__diagnostic__identity_error'].max()),
                                       maximum_excess_nats=float(values[f'{name}__diagnostic__excess_nats'].max()),
                                       diversity=float(values[f'{name}__diagnostic__diversity'].mean()),max_weight=float(values[f'{name}__diagnostic__max_weight'].mean())))
    # The trained model's sequential interface must match its batched output.
    x=source[0][0][:2,:17];full=model(x);state=None;seq=[]
    for t in range(x.shape[1]):p,state=model.step(x[:,t],state);seq.append(p)
    stream=float((full-torch.stack(seq,1)).abs().max());assert stream<.001
    coalition_stream=None
    if model.dual:
        state=None;seq=[]
        for t in range(x.shape[1]):p,state=model.step(x[:,t],state,mode='coalition');seq.append(p)
        coalition_stream=float((model(x,mode='coalition')-torch.stack(seq,1)).abs().max());assert coalition_stream<.001
    tag=f'mediation_eval_{task}_{kind}_{seed}';p=ROOT/'results'/(tag+'.npz');np.savez_compressed(p,**arrays)
    out=dict(kind=kind,task=task,seed=seed,rows=rows,bounds=bounds,trained_stream_error=stream,coalition_stream_error=coalition_stream,
             checkpoint_sha256=hashlib.sha256(cp.read_bytes()).hexdigest(),arrays_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),wall_seconds=time.perf_counter()-start)
    (ROOT/'results'/(tag+'.json')).write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2),flush=True)


@torch.no_grad()
def controls():
    torch.set_num_threads(1);arrays={};rows=[]
    for name,count,length,hazard,noise in CONDITIONS:
        d=episodes(11500001,count,length,hazard,noise)
        for mode,p in [('nominal',bayes(d)),('matched',bayes(d,hazard,noise)),('oracle',d['truth']),('abstain',torch.full_like(d['truth'],.5))]:
            vals=care_arrays(p,d)
            for k,v in vals.items():arrays[f'{name}__{mode}__{k}']=v.numpy()
            rows.append(dict(condition=name,mode=mode,metrics=summarize(arrays,f'{name}__{mode}__')))
    p=ROOT/'results/mediation_eval_controls.npz';np.savez_compressed(p,**arrays)
    (ROOT/'results/mediation_eval_controls.json').write_text(json.dumps(dict(rows=rows,arrays_sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2))


def job(pair):
    kind,task,seed=pair
    with (ROOT/'results'/f'log_mediation_eval_{task}_{kind}_{seed}.txt').open('w') as log:
        code=subprocess.run([sys.executable,__file__,'--kind',kind,'--task',task,'--seed',str(seed)],stdout=log,stderr=subprocess.STDOUT).returncode
    print(kind,task,seed,code,flush=True)
    if code:raise RuntimeError(pair)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--kind');p.add_argument('--task');p.add_argument('--seed',type=int,default=0);a=p.parse_args()
    if a.kind:run(a.kind,a.task,a.seed)
    else:
        from train_mediation import KINDS
        controls();pending=[(k,t,s) for s in range(3) for t in ['language','care'] for k in KINDS]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fs=[]
            while pending:
                for pair in pending[:]:
                    k,t,s=pair;n=1200 if t=='language' else 1000
                    if (ROOT/'results'/f'mediation_{t}_{k}_s{s}_n{n}.json').exists():fs.append(pool.submit(job,pair));pending.remove(pair)
                if pending:time.sleep(5)
            for f in fs:f.result()
