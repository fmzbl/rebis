"""Independent, reproducible LOVE experiments; no language-model SOTA claim."""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
import numpy as np
import scipy
from scipy.stats import t
from equilibrium import solve, weighted_fit, fit_torch, RelationshipMemory, reciprocal_scales

ROOT = Path(__file__).resolve().parent


def interval(values):
    values = np.asarray(values)
    return dict(mean=float(values.mean()), ci95_half=float(t.ppf(.975, len(values)-1)*values.std(ddof=1)/np.sqrt(len(values))), n=len(values))


def memory_experiments():
    rows, diagnostics = [], []
    for seed in range(30):
        rng = np.random.default_rng(41000 + seed)
        keys = rng.normal(size=(24, 6))
        keys /= np.linalg.norm(keys, axis=1, keepdims=True)
        values = rng.normal(size=(24, 3))
        prior = np.ones(24) / 24
        for method in ['ridge', 'love_0.01', 'love_0.1', 'love_1', 'love_100', 'kv_softmax']:
            if method == 'ridge':
                matrix, _, _, _ = weighted_fit(keys, values, prior, .01)
                prediction = keys @ matrix
            elif method == 'kv_softmax':
                scores = 64 * keys @ keys.T
                weights = np.exp(scores - scores.max(axis=-1, keepdims=True))
                prediction = weights @ values / weights.sum(axis=-1, keepdims=True)
            else:
                result = solve(keys, values, temperature=float(method.split('_')[1]))
                prediction = keys @ result.matrix
                diagnostics.append(dict(seed=seed,method=method,gap=result.gap,stationarity=result.stationarity,iterations=result.iterations))
            loss = np.sum((prediction - values)**2, axis=-1) / 2
            rows.append(dict(seed=seed, method=method, mean_loss=float(loss.mean()), worst_loss=float(loss.max())))
    # Correctness is external: a high-error corrupted relationship attracts effort.
    poison = []
    for seed in range(30):
        rng = np.random.default_rng(81000 + seed)
        keys = rng.normal(size=(24, 6))
        keys /= np.linalg.norm(keys, axis=1, keepdims=True)
        true_matrix = rng.normal(size=(6, 1))
        true_values = keys @ true_matrix
        values = true_values.copy()
        values[0, 0] += 8
        for method in ['ridge', 'love_0.1']:
            matrix = weighted_fit(keys, values, np.ones(24)/24, .01)[0] if method == 'ridge' else solve(keys, values).matrix
            clean_loss = np.mean((keys[1:] @ matrix - true_values[1:])**2)/2
            poison.append(dict(seed=seed, method=method, clean_loss=float(clean_loss)))
    # Exact equality under loss rescaling with matched temperature and ridge.
    rng = np.random.default_rng(333)
    k, v = rng.normal(size=(8, 4)), rng.normal(size=(8, 2))
    a = solve(k, v)
    b = solve(k, 3*v, temperature=.9)
    scaling_error = float(np.max(np.abs(b.matrix - 3*a.matrix)))
    perm = rng.permutation(8)
    c = solve(k[perm], v[perm])
    permutation_error = float(np.max(np.abs(c.matrix - a.matrix)))
    memory = RelationshipMemory(2, 1, capacity=2)
    memory.put('a', [1,0], [1])
    before = float(memory.read([1,0])[0])
    memory.put('a', [1,0], [-1])
    after = float(memory.read([1,0])[0])
    memory.delete('a')
    assert len(memory.records)==0 and np.all(memory.matrix==0)
    assert scaling_error < 1e-6 and permutation_error < 1e-6
    # Check the calibration identity against actual deletions, preserving 1/n.
    scales = reciprocal_scales(k, v)
    deleted_residuals = []
    for i in range(len(k)):
        keep = np.arange(len(k)) != i
        deleted_matrix = weighted_fit(k[keep], v[keep], np.full(keep.sum(), 1/len(k)), .01)[0]
        deleted_residuals.append(k[i] @ deleted_matrix - v[i])
    explicit_scales = np.sqrt(1 + np.sum(np.array(deleted_residuals)**2, axis=1)/.25)
    loo_error = float(np.max(np.abs(scales-explicit_scales)))
    assert loo_error < 1e-8
    reciprocal = RelationshipMemory(2, 1, capacity=2, reciprocal=True)
    reciprocal.put('a', [1,0], [1])
    reciprocal.put('a', [1,0], [-1])
    reciprocal_revision = float(reciprocal.read([1,0])[0])
    reciprocal.delete('a')
    assert reciprocal_revision < 0 and not reciprocal.records
    # One legitimate exception cannot be identified as such from consensus alone.
    dk, dv = np.ones((10, 1)), np.zeros((10, 1))
    dv[-1] = 4
    ds = reciprocal_scales(dk, dv)
    dissent = dict(plain_prediction=float(solve(dk, dv).matrix[0,0]),
                   reciprocal_prediction=float(solve(dk/ds[:,None], dv/ds[:,None]).matrix[0,0]),
                   majority_scale=float(ds[0]), exception_scale=float(ds[-1]))
    summary={m:{metric:interval([r[metric] for r in rows if r['method']==m]) for metric in ['mean_loss','worst_loss']} for m in sorted(set(r['method'] for r in rows))}
    return dict(rows=rows, diagnostics=diagnostics, summary=summary, poison=poison, scaling_error=scaling_error,
                permutation_error=permutation_error, revision=dict(before=before,after=after,deleted=True),
                calibration=dict(loo_scale_error=loo_error, reciprocal_revision=reciprocal_revision,
                                 reciprocal_deleted=True, dissent=dissent))


def make_models():
    import torch
    from torch import nn
    class FeatureMemory(nn.Module):
        def __init__(self, method):
            super().__init__()
            self.encoder=nn.Sequential(nn.Linear(4,32),nn.Tanh(),nn.Linear(32,8))
            self.method=method
            if method=='attention': self.log_scale=nn.Parameter(torch.tensor(2.0))
        def features(self,x):
            h=self.encoder(x)
            return torch.cat([h,torch.ones_like(h[...,:1])],-1)/3
        def forward(self,k,v,q):
            features,queries=self.features(k),self.features(q)
            fit_keys,fit_values=features,v
            if self.method in ['robust_ridge','reciprocal_love']:
                # Exact LOO identity for uniform ridge with fixed 1/n weights.
                # Detach this evidence calibration from the outer optimizer.
                with torch.no_grad():
                    n=features.shape[1]
                    gram=features.transpose(1,2)@features/n+.01*torch.eye(9,dtype=features.dtype)
                    base=torch.linalg.solve(gram,features.transpose(1,2)@v/n)
                    leverage=(features*torch.linalg.solve(gram,features.transpose(1,2)).transpose(1,2)).sum(-1)/n
                    loo=(features@base-v)/(1-leverage).clamp_min(1e-8)[...,None]
                    scale=(1+loo.square().sum(-1)/.25).sqrt()
                fit_keys=features/scale[...,None]
                fit_values=v/scale[...,None]
            if self.method in ['love','reciprocal_love']:
                matrix,_=fit_torch(fit_keys,fit_values,temperature=.1,ridge=.01,iterations=8)
            elif self.method in ['ridge','robust_ridge']:
                w=features.new_full(features.shape[:2],1/features.shape[1])
                gram=fit_keys.transpose(1,2)@(fit_keys*w[...,None])+.01*torch.eye(9,dtype=features.dtype)
                matrix=torch.linalg.solve(gram,fit_keys.transpose(1,2)@(fit_values*w[...,None]))
            else:
                norm=torch.nn.functional.normalize
                weights=(norm(queries,dim=-1)@norm(features,dim=-1).transpose(1,2)*self.log_scale.exp().clamp(max=100)).softmax(-1)
                return weights@v
            return queries@matrix
    class Transformer(nn.Module):
        def __init__(self):
            super().__init__()
            self.input=nn.Linear(6,32)
            layer=nn.TransformerEncoderLayer(32,4,64,dropout=0,batch_first=True,norm_first=True,activation='gelu')
            self.blocks=nn.TransformerEncoder(layer,2,enable_nested_tensor=False)
            self.output=nn.Linear(32,1)
        def forward(self,k,v,q):
            b,n,_=k.shape; nq=q.shape[1]
            context=torch.cat([k,v,torch.zeros_like(v)],-1)
            context=context[:,None].expand(-1,nq,-1,-1).reshape(b*nq,n,6)
            query=torch.cat([q,torch.zeros_like(q[...,:1]),torch.ones_like(q[...,:1])],-1).reshape(b*nq,1,6)
            tokens=self.input(torch.cat([context,query],1))
            mask=torch.ones((n+1,n+1),dtype=torch.bool).triu(1)
            hidden=self.blocks(tokens,mask=mask)
            return self.output(hidden[:,-1]).reshape(b,nq,1)
    return FeatureMemory,Transformer


def episode(generator,batch=16,context=12,queries=8,positive=.85,poison=False):
    import torch
    dtype=torch.float64
    k=torch.rand(batch,context,4,generator=generator,dtype=dtype)*2-1
    sign=torch.where(torch.rand(batch,context,generator=generator,dtype=dtype)<positive,1.,-1.)
    k[:,:,0]=k[:,:,0].abs()*sign
    q=torch.rand(batch,queries,4,generator=generator,dtype=dtype)*2-1
    coefficients=torch.randn(batch,4,1,generator=generator,dtype=dtype)/2
    bias=torch.randn(batch,1,1,generator=generator,dtype=dtype)*.2
    def latent(x):
        return torch.stack([x[:,:,0],x[:,:,1],torch.sin(np.pi*x[:,:,2]/2),x[:,:,3]**2-1/3],-1)
    clean=latent(k)@coefficients+bias
    v=clean+.05*torch.randn(batch,context,1,generator=generator,dtype=dtype)
    if poison: v[:,0,0]+=5
    targets=latent(q)@coefficients+bias
    return k,v,q,targets


def training_experiments(steps):
    import torch
    torch.set_num_threads(1)
    FeatureMemory,Transformer=make_models()
    runs=[]
    for seed in [0,1,2]:
        for method in ['ridge','love','robust_ridge','reciprocal_love','attention','transformer']:
            torch.manual_seed(1200+seed)
            model=(Transformer() if method=='transformer' else FeatureMemory(method)).double()
            optimizer=torch.optim.AdamW(model.parameters(),lr=.003)
            generator=torch.Generator().manual_seed(72000+seed)
            history=[];start=time.perf_counter()
            for step in range(steps):
                k,v,q,target=episode(generator)
                optimizer.zero_grad()
                loss=(model(k,v,q)-target).square().mean()
                loss.backward()
                if not all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters()):
                    raise RuntimeError('nonfinite gradient')
                torch.nn.utils.clip_grad_norm_(model.parameters(),5)
                optimizer.step()
                if step in [0,steps-1] or (step+1)%100==0:history.append(dict(step=step+1,loss=loss.item()))
            elapsed=time.perf_counter()-start
            conditions={}
            model.eval()
            with torch.no_grad():
                for name,context,positive,poison in [('matched',12,.85,False),('balanced',12,.5,False),('longer',24,.85,False),('corrupted',12,.85,True)]:
                    test_generator=torch.Generator().manual_seed(950000)
                    losses=[]
                    for _ in range(8):
                        k,v,q,target=episode(test_generator,context=context,positive=positive,poison=poison)
                        prediction=model(k,v,q)
                        losses.extend((prediction-target).square().mean((1,2)).tolist())
                    conditions[name]=dict(mse=float(np.mean(losses)),episode_losses=losses)
                # Adding/changing other queries cannot influence the first query.
                k,v,q,target=episode(torch.Generator().manual_seed(914))
                initial=model(k,v,q)
                other=q.clone();other[:,1:]+=100
                independence=(initial[:,0]-model(k,v,other)[:,0]).abs().max().item()
                numerical=None
                if method=='love':
                    kk=model.features(k[:1])
                    approx,w=fit_torch(kk,v[:1])
                    exact=solve(kk[0].numpy(),v[0].numpy())
                    numerical=dict(max_matrix_difference=float(np.abs(approx[0].numpy()-exact.matrix).max()))
            record=dict(seed=seed,method=method,parameters=sum(p.numel() for p in model.parameters()),steps=steps,
                        training_seconds=elapsed,history=history,conditions=conditions,query_independence_error=independence,numerical=numerical)
            runs.append(record)
            # Retain every evaluated model so all reported predictions are reproducible.
            torch.save(dict(state_dict=model.state_dict(),method=method,seed=seed,steps=steps),ROOT/'checkpoints'/f'{method}-{seed}.pt')
            print(json.dumps({k:record[k] for k in ['seed','method','parameters','training_seconds']}),flush=True)
            print({name:value['mse'] for name,value in conditions.items()},flush=True)
            (ROOT/'training-progress.json').write_text(json.dumps(runs,indent=2))
    summary={method:{condition:interval([r['conditions'][condition]['mse'] for r in runs if r['method']==method]) for condition in ['matched','balanced','longer','corrupted']} for method in ['ridge','love','robust_ridge','reciprocal_love','attention','transformer']}
    return dict(runs=runs,summary=summary,steps=steps,torch_version=torch.__version__,scope='Held-out synthetic conditional regression, not natural-language modeling.')


def plots(result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,3.7),layout='constrained')
    s=result['memory']['summary']
    names=['ridge','love_100','love_1','love_0.1','love_0.01']
    axes[0].plot([s[n]['mean_loss']['mean'] for n in names],[s[n]['worst_loss']['mean'] for n in names],'o-')
    offsets=[(8,8),(8,-10),(6,7),(0,9),(-38,-14)]
    for n,offset in zip(names,offsets):axes[0].annotate(n.replace('love_','T='),(s[n]['mean_loss']['mean'],s[n]['worst_loss']['mean']),fontsize=8,xytext=offset,textcoords='offset points')
    axes[0].set_xlim(1.04,1.39);axes[0].set_ylim(1.65,3.6)
    axes[0].set_xlabel('Mean relationship loss');axes[0].set_ylabel('Worst relationship loss')
    names=['ridge','love_0.1'];values=[np.mean([r['clean_loss'] for r in result['memory']['poison'] if r['method']==n]) for n in names]
    axes[1].bar(['Ridge','LOVE, T=0.1'],values,color=['#7d8790','#286889']);axes[1].set_ylabel('Clean-relationship loss\nafter one corrupted target')
    fig.savefig(ROOT/'tradeoffs.pdf');plt.close(fig)


def main():
    p=argparse.ArgumentParser();p.add_argument('--steps',type=int,default=1000);p.add_argument('--skip-training',action='store_true');args=p.parse_args()
    (ROOT/'checkpoints').mkdir(exist_ok=True)
    result=dict(date='2026-09-08',environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),memory=memory_experiments())
    if not args.skip_training:result['training']=training_experiments(args.steps)
    result['code_sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['equilibrium.py','experiments.py']}
    (ROOT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    plots(result)
    if (ROOT/'training-progress.json').exists():(ROOT/'training-progress.json').unlink()
    print('Complete',json.dumps(result.get('training',{}).get('summary',{})),flush=True)


if __name__=='__main__':main()
