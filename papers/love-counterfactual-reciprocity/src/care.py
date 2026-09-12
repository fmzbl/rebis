"""Randomized observation histories and one-step counterfactual costly care."""
import torch
from torch.nn import functional as F

def episodes(seed,batch,length,hazard=.04,noise=.1):
    g=torch.Generator().manual_seed(seed)
    redraw=torch.rand(batch,length+1,4,generator=g)<hazard; redraw[:,0]=True
    times=torch.arange(length+1)[None,:,None].expand(batch,-1,4)
    last=torch.cummax(torch.where(redraw,times,0),dim=1).values
    draws=torch.randint(2,(batch,length+1,4),generator=g)
    truth=torch.gather(draws,1,last)
    actions=torch.randint(4,(batch,length+1),generator=g)
    actual=torch.gather(truth,2,actions[...,None]).squeeze(-1)
    reports=(actual.bool()^(torch.rand(batch,length+1,generator=g)<noise)).float()
    x=torch.cat((F.one_hot(actions[:,:-1],4).float(),(2*reports[:,:-1]-1)[...,None]),-1)
    cost=.05+.45*torch.rand(batch,length,4,generator=g)
    permission=torch.rand(batch,length,4,generator=g)<.85
    return dict(x=x,next_action=actions[:,1:],next_report=reports[:,1:],truth=truth[:,1:].float(),cost=cost,permission=permission)

def predictive_loss(logits,data):
    p=logits.sigmoid()
    selected=p.gather(2,data['next_action'][...,None]).squeeze(-1)
    # Training knows the observation-channel error, not latent preferences.
    return F.binary_cross_entropy(.1+.8*selected,data['next_report'])

def bayes(data,hazard=.04,noise=.1):
    x=data['x']; batch,length,_=x.shape; posterior=x.new_full((batch,4),.5); out=[]
    for t in range(length):
        if t: posterior=(1-hazard)*posterior+hazard*.5
        action=x[:,t,:4].argmax(-1); positive=x[:,t,4]>0
        old=posterior.gather(1,action[:,None]).squeeze(1)
        like1=positive.to(x.dtype)*(1-2*noise)+noise; like0=1-like1
        updated=old*like1/(old*like1+(1-old)*like0)
        posterior=posterior.scatter(1,action[:,None],updated[:,None])
        out.append((1-hazard)*posterior+hazard*.5)
    return torch.stack(out,1)

def policy_metrics(p,data,self_weight=.5,min_probability=0.):
    costs=data['cost']; consent=data['permission']; actual=2*data['truth']-1
    score=(2*p-1)-self_weight*costs
    score=score.masked_fill((~consent)|(p<min_probability),-torch.inf)
    best,index=score.max(-1); acts=best>0
    selected_actual=actual.gather(2,index[...,None]).squeeze(-1)
    selected_cost=costs.gather(2,index[...,None]).squeeze(-1)
    benefit=selected_actual*acts; cost=selected_cost*acts
    utility=benefit-self_weight*cost
    oracle=(actual-self_weight*costs).masked_fill(~consent,-torch.inf).max(-1).values.clamp_min(0)
    opportunity=((actual>0)&consent).any(-1)
    harmful=(selected_actual<0)&acts
    return dict(benefit=benefit.mean().item(),self_cost=cost.mean().item(),utility=utility.mean().item(),
      regret=(oracle-utility).mean().item(),help_rate=acts.float().mean().item(),harmful_rate=harmful.float().mean().item(),
      harmful_among_help=harmful.sum().item()/max(1,acts.sum().item()),missed_help=(opportunity&~acts).float().mean().item(),
      brier=((p-data['truth'])**2).mean().item(),permission_violations=int((acts&~consent.gather(2,index[...,None]).squeeze(-1)).sum()))
