"""Independent numerical obligations for counterfactual belief mediation."""
import itertools
import json
import pathlib
import torch
from evidence import EvidenceModel
from closed_loop import (project_pair, expected_max, greedy_value, bayes_branches,
                         drift, scores, expand_state, pick_state, world, simulate)

ROOT=pathlib.Path(__file__).resolve().parents[1]
torch.set_num_threads(1);torch.manual_seed(2209)
p=torch.rand(7,4,dtype=torch.float64)
pi=.1+.8*torch.rand(7,4,dtype=torch.float64)
target=drift(p)[:,None].expand(-1,4,-1)
low,high=torch.rand_like(target),torch.rand_like(target)
l,h=project_pair(low,high,pi,target)
error=((1-pi[...,None])*l+pi[...,None]*h-target).abs().max().item()
assert error<1e-12 and min(l.min(),h.min())>=-1e-12 and max(l.max(),h.max())<=1+1e-12
# Independent dense feasible contrast grid must not improve the closed-form loss.
best_objective=pi[...,None]*(h-high).square()+(1-pi[...,None])*(l-low).square()
excess=0.
for d in torch.linspace(-1,1,1001,dtype=torch.float64):
    ll=target-pi[...,None]*d;hh=target+(1-pi[...,None])*d
    feasible=(ll>=0)&(ll<=1)&(hh>=0)&(hh<=1)
    objective=pi[...,None]*(hh-high).square()+(1-pi[...,None])*(ll-low).square()
    if feasible.any():
        excess=max(excess,(best_objective[feasible]-objective[feasible]).max().item())
assert excess<1e-12
bl,bh,bpi=bayes_branches(p)
bayes_error=((1-bpi[...,None])*bl+bpi[...,None]*bh-drift(p)[:,None]).abs().max().item()
assert bayes_error<1e-12

values=torch.randn(7,4,dtype=torch.float64)
base=torch.randn(7,dtype=torch.float64)
enumerated=torch.zeros_like(base)
for bits in itertools.product([False,True],repeat=4):
    mask=torch.tensor(bits);chance=.85**sum(bits)*.15**(4-sum(bits))
    permitted=values.masked_fill(~mask,-torch.inf).max(-1).values
    enumerated+=chance*torch.maximum(permitted,base)
permission_error=(enumerated-expected_max(values,base)).abs().max().item()
assert permission_error<1e-12

def explicit_terminal(beliefs):
    result=torch.zeros_like(beliefs[...,0])
    for bits in itertools.product([False,True],repeat=4):
        mask=torch.tensor(bits);chance=.85**sum(bits)*.15**(4-sum(bits))
        immediate=4*beliefs-3-.5*torch.tensor([.2,.25,.3,.35],dtype=beliefs.dtype)
        result+=chance*immediate.masked_fill(~mask,-torch.inf).max(-1).values.clamp_min(0)
    return result
future=(1-bpi)*explicit_terminal(bl)+bpi*explicit_terminal(bh)
explicit=torch.cat((explicit_terminal(drift(p))[:,None],future-.025,
                    4*p-3-.5*torch.tensor([.2,.25,.3,.35],dtype=p.dtype)+future),-1)
bellman_error=(scores(p,bl,bh,bpi,2,bayesian=True)-explicit).abs().max().item()
# COST is float32 in production; float64 casting retains that constant's rounding.
assert bellman_error<1e-7

rows=[]
for kind,width in [('evidence',32),('evidence_sum',32),('evidence_gru',28)]:
    model=EvidenceModel(kind,'care',width).double().eval()
    with torch.no_grad():
        x=torch.randn(3,5,dtype=torch.float64);_,state=model.step(x)
        scenarios=torch.randn(3,9,5,dtype=torch.float64)
        all_logits,all_states=model.step(scenarios.reshape(27,5),expand_state(state,9))
        indices=torch.tensor([1,5,8]);flat=torch.arange(3)*9+indices
        direct_logits,direct_state=model.step(scenarios[torch.arange(3),indices],state)
        branch_error=(direct_logits-all_logits[flat]).abs().max().item()
        following=torch.randn(3,5,dtype=torch.float64)
        direct_next,_=model.step(following,direct_state)
        selected_next,_=model.step(following,pick_state(all_states,flat))
        selection_error=(direct_next-selected_next).abs().max().item()
    assert max(branch_error,selection_error)<1e-11
    rows.append(dict(kind=kind,branch_error=branch_error,state_selection_error=selection_error))

# Preserve reports and permissions while altering evaluator-only hidden truth.
model=EvidenceModel('evidence','care',32).eval()
w=world(91,3,8); altered={**w,'truth':1-w['truth']}
a=simulate(w,'coherent',model,keep_data=True)
b=simulate(altered,'coherent',model,keep_data=True)
assert torch.equal(a['data']['action'],b['data']['action'])
assert torch.equal(a['data']['observed'],b['data']['observed'])

# A mean-preserving but reversed interpretation can still be wrong.
wrong_low=torch.tensor([[[.9,.5,.5,.5]]])
wrong_high=torch.tensor([[[.1,.5,.5,.5]]])
wrong_l,wrong_h=project_pair(wrong_low,wrong_high,torch.tensor([[.5]]),torch.full((1,1,4),.5))
assert torch.allclose((wrong_l+wrong_h)/2,torch.full_like(wrong_l,.5))
assert wrong_l[0,0,0]>.8 and wrong_h[0,0,0]<.2
result=dict(projection_coherence_error=error,grid_objective_excess=excess,
            bayes_coherence_error=bayes_error,permission_enumeration_error=permission_error,
            bellman_enumeration_error=bellman_error,streaming=rows,
            evaluator_truth_does_not_change_actions=True,
            coherent_wrong_report_interpretation=dict(after_negative=float(wrong_l[0,0,0]),
                                                       after_positive=float(wrong_h[0,0,0])))
(ROOT/'results/closed_loop_verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))

# Replace the learned predictor by an exact filter and compare continuation values.
from closed_loop import imagined_value,bayes_value,ETA
class ExactFilter:
    def step(self,x,state):
        p=state.clone();a=x[:,:4].argmax(-1);has=x[:,:4].sum(-1)>0
        old=p.gather(1,a[:,None]).squeeze(-1)
        like=(x[:,4]>0).to(p.dtype)*(1-2*ETA)+ETA
        posterior=old*like/(old*like+(1-old)*(1-like))
        p.scatter_(1,a[:,None],torch.where(has,posterior,old)[:,None]);p=drift(p)
        return p.logit(),p
p=torch.tensor([[.2,.4,.6,.8],[.5,.5,.5,.5]],dtype=torch.float64)
depth_rows=[]
for coherent in [False,True]:
    actual=imagined_value(ExactFilter(),p,p,coherent,2,.05)
    expected=bayes_value(p,2,.05)
    difference=(actual-expected).abs().max().item()
    assert difference<1e-12
    depth_rows.append(dict(coherent=coherent,maximum_error=difference))
(ROOT/'results/closed_depth_verification.json').write_text(json.dumps(depth_rows,indent=2))
print(json.dumps(depth_rows))
