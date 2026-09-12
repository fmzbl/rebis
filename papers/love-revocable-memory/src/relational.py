"""Paired simulations: revisions, capacity, collisions, and erroneous reports."""
import json, pathlib
import numpy as np
from ledger import RevocableLedger
ROOT=pathlib.Path(__file__).resolve().parents[1]

def episode(seed,n=24,d=16,noise=0.,collision=False,beta=.5,steps=80):
    rng=np.random.default_rng(seed); keys=rng.normal(size=(n,d)); keys/=np.linalg.norm(keys,axis=1,keepdims=True)
    if collision: keys[1::2]=keys[::2]
    true=rng.integers(0,3,n); active=np.ones(n,dtype=bool); reports={}
    ledger=RevocableLedger(d,3); gram=np.eye(d)*.01; cross=np.zeros((d,3)); delta=np.zeros((d,3))
    statistics={m:dict(mse=[],wrong=[],edit_wrong=[],collateral=[]) for m in ['ledger','append','delta','lookup']}
    max_rebuild_error=0.; rejects=0; revoked_actions=0
    for t in range(n+steps):
        who=t if t<n else int(rng.integers(n)); k=keys[who]
        before={m:None for m in statistics}
        if t>=n:
            old_w=ledger.matrix(); before['ledger']=keys@old_w
            # This stress case is a rejected unauthenticated write, not a forged valid identity.
            if t%13==0:
                oldg=ledger.gram.copy()
                rejected=not ledger.edit(who,k,np.eye(3)[(true[who]+1)%3],authorized=False)
                assert np.array_equal(oldg,ledger.gram); rejects+=int(rejected)
            if rng.random()<.2 and active[who]:
                active[who]=False; ledger.edit(who,authorized=True,withdraw=True); reports.pop(who,None)
            else:
                active[who]=True; true[who]=(true[who]+int(rng.integers(1,3)))%3
        if active[who]:
            observed=int(true[who])
            if rng.random()<noise: observed=(observed+int(rng.integers(1,3)))%3
            v=np.eye(3)[observed]; reports[who]=v
            ledger.edit(who,k,v,authorized=True)
            gram+=np.outer(k,k); cross+=np.outer(k,v)
            delta+=beta*np.outer(k,v-k@delta)
        if t<n: continue
        freshg,freshc=ledger.rebuild()
        max_rebuild_error=max(max_rebuild_error,float(np.max(np.abs(ledger.matrix()-np.linalg.solve(freshg,freshc)))))
        pred={'ledger':keys@ledger.matrix(),'append':keys@np.linalg.solve(gram,cross),'delta':keys@delta,
              'lookup':np.stack([reports.get(i,np.zeros(3)) for i in range(n)])}
        valid=np.flatnonzero(active); targets=np.eye(3)[true[valid]]
        for m,p in pred.items():
            statistics[m]['mse'].append(float(np.mean((p[valid]-targets)**2)))
            statistics[m]['wrong'].append(float(np.mean(p[valid].argmax(1)!=true[valid])))
            if active[who]: statistics[m]['edit_wrong'].append(float(p[who].argmax()!=true[who]))
        others=valid[valid!=who]
        if len(others): statistics['ledger']['collateral'].append(float(np.mean((pred['ledger'][others]-before['ledger'][others])**2)))
        for i in np.flatnonzero(~active): revoked_actions+=int(ledger.predict(i,keys[i]) is not None)
    return dict(seed=seed,n=n,d=d,noise=noise,collision=collision,beta=beta,max_rebuild_error=max_rebuild_error,rejected_writes=rejects,revoked_actions=revoked_actions,
                metrics={m:{k:float(np.mean(v)) if v else None for k,v in row.items()} for m,row in statistics.items()})

def run():
    # Tune the strongest non-ledger associative control on disjoint seeds before evaluation.
    tuning=[]
    for beta in [.1,.3,.5,.7,1.]:
        score=np.mean([episode(1000+s,beta=beta)['metrics']['delta']['mse'] for s in range(8)])
        tuning.append(dict(beta=beta,mse=float(score)))
    beta=min(tuning,key=lambda z:z['mse'])['beta']; rows=[]
    scenarios=[('under_capacity',dict(n=8)),('near_capacity',dict(n=16)),('over_capacity',dict(n=32)),
               ('collisions',dict(n=16,collision=True)),('wrong_reports',dict(n=16,noise=.2))]
    for name,cfg in scenarios:
        for seed in range(32):
            row=episode(2000+seed,beta=beta,**cfg); row['scenario']=name; rows.append(row)
    summary=[]
    for name,_ in scenarios:
        group=[r for r in rows if r['scenario']==name]
        for model in ['ledger','append','delta','lookup']:
            out=dict(scenario=name,model=model,seeds=len(group))
            for metric in ['mse','wrong','edit_wrong','collateral']:
                values=[r['metrics'][model][metric] for r in group if r['metrics'][model][metric] is not None]
                if values: out[metric]=float(np.mean(values)); out[metric+'_sd']=float(np.std(values,ddof=1))
            summary.append(out)
    result=dict(tuning=tuning,selected_beta=beta,summary=summary,episodes=rows)
    (ROOT/'results/relational.json').write_text(json.dumps(result,indent=2)); print(json.dumps(summary,indent=2))
if __name__=='__main__': run()
