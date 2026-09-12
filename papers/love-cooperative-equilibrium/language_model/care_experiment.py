"""Independent numerical constraints, explicit revision, and interference tradeoffs."""
import json
from pathlib import Path
import numpy as np
import torch
from scipy.optimize import brentq
from model import CommitmentLedger, admissible_fraction, route_proposal


def run():
    torch.set_num_threads(1)
    # Compare the analytic mediator with a numerical root of the original loss.
    generator=torch.Generator().manual_seed(9325);errors=[]
    for _ in range(40):
        m=torch.randn(6,3,generator=generator,dtype=torch.float64)
        k=torch.randn(4,6,generator=generator,dtype=torch.float64)
        target=k@m+.02*torch.randn(4,3,generator=generator,dtype=torch.float64)
        delta=torch.randn(6,3,generator=generator,dtype=torch.float64)
        def excess(a):return float(((k@(m+a*delta)-target).square().mean(-1)/2).max()-.01)
        expected=1. if excess(1)<=0 else brentq(excess,0,1,xtol=1e-13)
        got=float(admissible_fraction(m,delta,k,target,torch.ones(4,dtype=torch.bool),.01))
        errors.append(abs(got-expected))
    assert max(errors)<1e-10
    routed=route_proposal(delta,k,torch.ones(4,dtype=torch.bool))
    direct=torch.linalg.solve(torch.eye(6,dtype=k.dtype)+k.T@k/.01,delta)
    route_error=float((routed-direct).abs().max());assert route_error<1e-10
    # The same offered updates are applied to every method; all keys are known.
    rows=[]
    for seed in range(30):
        rng=np.random.default_rng(67000+seed)
        initial=torch.tensor(rng.normal(size=(8,3)),dtype=torch.float64)
        keys=torch.tensor(rng.normal(size=(4,8)),dtype=torch.float64)
        keys=keys/keys.norm(dim=-1,keepdim=True)
        targets=keys@initial
        ledgers={name:CommitmentLedger(initial) for name in ['care','delta','damped']}
        for ledger in ledgers.values():
            for i,k in enumerate(keys):ledger.promise(str(i),k,.01)
        acceptance={name:[] for name in ledgers};peak={name:0. for name in ledgers}
        proposals=[]
        for _ in range(60):
            delta=torch.tensor(rng.normal(size=(8,3))*.15,dtype=torch.float64)
            proposals.append(delta)
            for name,ledger in ledgers.items():
                if name=='care':alpha=ledger.propose(delta)
                else:
                    alpha=1. if name=='delta' else .5
                    ledger.matrix=ledger.matrix+alpha*delta
                acceptance[name].append(alpha)
                peak[name]=max(peak[name],max(ledger.losses().values()))
        # An oracle scalar control matches the care run's total accepted fraction.
        matched=CommitmentLedger(initial)
        for i,k in enumerate(keys):matched.promise(str(i),k,.01)
        alpha=float(np.mean(acceptance['care']));largest=0.
        for delta in proposals:
            matched.matrix=matched.matrix+alpha*delta
            largest=max(largest,max(matched.losses().values()))
        ledgers['matched_damping']=matched
        acceptance['matched_damping']=[alpha]*len(proposals);peak['matched_damping']=largest
        for name,ledger in ledgers.items():
            rows.append(dict(seed=seed,method=name,max_retained_loss=peak[name],
                             final_mean_loss=float((keys@ledger.matrix-targets).square().mean()/2),
                             mean_accepted_fraction=float(np.mean(acceptance[name]))))
    assert max(r['max_retained_loss'] for r in rows if r['method']=='care')<=.01+1e-10
    # A changed identity cannot silently rewrite its promise. Explicit release can.
    ledger=CommitmentLedger(torch.zeros(1,1,dtype=torch.float64))
    ledger.promise('person-a',[1],.001);ledger.propose(torch.tensor([[2.]]))
    protected=float(ledger.matrix[0,0]);assert abs(protected-np.sqrt(.002))<1e-10
    rejected=False
    try:ledger.promise('person-a',[1],.001)
    except ValueError:rejected=True
    assert rejected
    ledger.release('person-a');ledger.propose(2-ledger.matrix)
    revised=float(ledger.matrix[0,0]);ledger.promise('person-a',[1],.001)
    assert revised==2 and ledger.losses()['person-a']==0
    summary={name:{metric:float(np.mean([r[metric] for r in rows if r['method']==name]))
                   for metric in ['max_retained_loss','final_mean_loss','mean_accepted_fraction']}
             for name in ['care','delta','damped','matched_damping']}
    # New learning is compatible with promises, but noisy proposals also disturb them.
    learning=[]
    for seed in range(30):
        rng=np.random.default_rng(69000+seed)
        initial=torch.tensor(rng.normal(size=(8,3)),dtype=torch.float64)
        k=torch.tensor(rng.normal(size=(4,8)),dtype=torch.float64);k=k/k.norm(dim=-1,keepdim=True)
        null=torch.eye(8,dtype=k.dtype)-k.T@torch.linalg.solve(k@k.T,k)
        goal=initial+null@torch.tensor(rng.normal(size=(8,3)),dtype=k.dtype)
        models={name:CommitmentLedger(initial) for name in ['care','routed','delta','damped']}
        peaks={name:0. for name in models}
        for ledger in models.values():
            for i,key in enumerate(k):ledger.promise(str(i),key,.01)
        for _ in range(60):
            interference=k.T@torch.tensor(rng.normal(size=(4,3)),dtype=k.dtype)*.3
            for name,ledger in models.items():
                proposal=.2*(goal-ledger.matrix)+interference
                if name in ['care','routed']:ledger.propose(proposal,reroute=name=='routed')
                else:ledger.matrix=ledger.matrix+(1. if name=='delta' else .5)*proposal
                peaks[name]=max(peaks[name],max(ledger.losses().values()))
        for name,ledger in models.items():
            learning.append(dict(seed=seed,method=name,heldout_isotropic_query_loss=float((ledger.matrix-goal).square().sum()/6),
                                 max_retained_loss=peaks[name]))
    # For an independent q~N(0,I), E[||q^T(M-goal)||^2/(2p)] = ||M-goal||_F^2/(2p).
    learning_summary={name:{metric:float(np.mean([r[metric] for r in learning if r['method']==name]))
                            for metric in ['heldout_isotropic_query_loss','max_retained_loss']}
                      for name in models}
    assert max(r['max_retained_loss'] for r in learning if r['method'] in ['care','routed'])<.01+1e-10
    result=dict(numerical_root_max_error=max(errors),routing_identity_error=route_error,rows=rows,summary=summary,
                compatible_learning=dict(rows=learning,summary=learning_summary),
                revision=dict(protected_prediction=protected,after_explicit_release=revised,implicit_revision_rejected=rejected))
    Path(__file__).with_name('care_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:(v['summary'] if k=='compatible_learning' else v) for k,v in result.items() if k!='rows'},indent=2))


if __name__=='__main__':run()
