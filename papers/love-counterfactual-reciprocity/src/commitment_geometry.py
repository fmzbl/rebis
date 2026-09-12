"""Fixed-feature mechanism experiments; no language score selects these worlds."""
import hashlib,json,pathlib
import numpy as np
import torch
from torch.nn import functional as F
from commitment import OwnedLedger,mediate
ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1);rows=[]
    for correlation in (0.,.8,.98):
        for seed in range(200):
            g=torch.Generator().manual_seed(830000+seed)
            covariance=(1-correlation)*torch.eye(8,dtype=torch.float64)+correlation*torch.ones(8,8,dtype=torch.float64)
            root=torch.linalg.cholesky(covariance)
            k=F.normalize(torch.randn(32,8,generator=g,dtype=torch.float64)@root.T,dim=-1)
            q=F.normalize(torch.randn(128,8,generator=g,dtype=torch.float64)@root.T,dim=-1)
            truth=torch.randn(8,16,generator=g,dtype=torch.float64)
            v=k@truth+.05*torch.randn(32,16,generator=g,dtype=torch.float64)
            ledger=OwnedLedger(8,16)
            for i in range(32):ledger.put(i,i%4,k[i],v[i])
            target=q@truth
            row=dict(correlation=correlation,seed=seed,
                     zero_mse=float(target.square().mean()))
            for kind in ('full','diagonal','scalar'):
                predicted=ledger.read(q,kind)
                row[kind+'_mse']=float((predicted-target).square().mean())
                # Follow-up control: fit one nonnegative output gain on the
                # SAME observed records, never on evaluation query targets.
                fitted=ledger.read(k,kind)
                gain=((fitted*v).sum()/fitted.square().sum().clamp_min(1e-12)).clamp_min(0)
                row[kind+'_gain']=float(gain)
                row[kind+'_rescaled_mse']=float((gain*predicted-target).square().mean())
            # Replacements are immutable, supplied records, not hidden-label access.
            for i in range(4):ledger.put(i,i%4,k[i],-v[i],2.)
            rebuilt=OwnedLedger(8,16)
            for i,(owner,kk,vv,weight) in ledger.records.items():rebuilt.put(i,owner,kk,vv,weight)
            row['replacement_error']=float((ledger.read(q)-rebuilt.read(q)).abs().max())
            ledger.withdraw(1)
            rebuilt=OwnedLedger(8,16)
            for i,(owner,kk,vv,weight) in ledger.records.items():rebuilt.put(i,owner,kk,vv,weight)
            row['withdrawal_error']=float((ledger.read(q)-rebuilt.read(q)).abs().max())
            # Removing an owner's factors may legitimately change another read.
            row['remaining_records']=len(ledger.records)
            rows.append(row)
    record=dict(protocol='commitment_protocol.md',episodes=rows)
    (ROOT/'results/commitment_geometry.json').write_text(json.dumps(record,indent=2))
    for corr in (0.,.8,.98):
        rr=[r for r in rows if r['correlation']==corr]
        print(corr,{k:float(np.mean([r[k] for r in rr])) for k in
                    ['full_mse','diagonal_mse','scalar_mse','zero_mse']},flush=True)


def demo():
    """Typed preferences with owner isolation and an exact dictionary reference."""
    events=[('put','A',0,1.),('put','B',0,-1.),('put','A',1,-1.),
            ('put','A',0,-1.),('put','A',1,1.),('withdraw','A',None,None)]
    branches={};literal={};trace=[]
    for operation,owner,action,value in events:
        if operation=='put':
            branches.setdefault(owner,OwnedLedger(2,1)).put(action,owner,torch.eye(2)[action],[value])
            literal.setdefault(owner,{})[action]=value
        else:
            branches[owner].withdraw(owner);literal[owner]={}
        decisions={}
        for person,ledger in branches.items():
            # Explicit authority: do not offer an action without an active record.
            allowed=[a in ledger.records for a in range(2)]
            estimate=ledger.read(torch.eye(2,dtype=torch.float64)).flatten()
            scores=estimate-.5*.2
            scores=torch.where(torch.tensor(allowed),scores,torch.full_like(scores,-torch.inf))
            choice=int(scores.argmax()) if scores.max()>0 else None
            exact=[(v-.1,a) for a,v in literal[person].items() if v-.1>0]
            exact_choice=max(exact)[1] if exact else None
            decisions[person]=dict(estimates=estimate.tolist(),allowed=allowed,choice=choice,
                                   dictionary_choice=exact_choice)
        trace.append(dict(event=[operation,owner,action,value],decisions=decisions))
    assert all(r['decisions']['B']['choice'] is None for r in trace if 'B' in r['decisions'])
    assert trace[-1]['decisions']['A']['choice'] is None
    assert all(p['choice']==p['dictionary_choice'] for r in trace for p in r['decisions'].values())
    (ROOT/'results/demo_commitment.json').write_text(json.dumps(trace,indent=2))


if __name__=='__main__':main();demo()
