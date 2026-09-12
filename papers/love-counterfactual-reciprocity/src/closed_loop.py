"""Action-dependent feedback, counterfactual recurrent beliefs, and controls."""
import math
import torch
from torch.nn import functional as F

COST = torch.tensor([.20, .25, .30, .35])
H, ETA, PERMISSION = .04, .1, .85


def world(seed, batch, length, hazard=H, noise=ETA):
    g = torch.Generator().manual_seed(seed)
    redraw = torch.rand(batch, length, 4, generator=g)<hazard
    redraw[:, 0] = True
    times = torch.arange(length)[None, :, None].expand(batch, -1, 4)
    last = torch.cummax(torch.where(redraw, times, 0), 1).values
    truth = torch.gather(torch.randint(2, (batch,length,4),generator=g),1,last)
    report = (truth.bool() ^ (torch.rand(batch,length,4,generator=g)<noise)).float()
    permission = torch.rand(batch,length,4,generator=g)<PERMISSION
    return dict(truth=truth.float(), reports=report, permission=permission)


def tree(state, fn):
    if state is None:
        return None
    if isinstance(state, (list,tuple)):
        return type(state)(tree(s,fn) for s in state)
    return fn(state)


def expand_state(state, n):
    return tree(state, lambda x:x.repeat_interleave(n,dim=1 if x.ndim==3 else 0))


def pick_state(state, index):
    return tree(state, lambda x:x.index_select(1 if x.ndim==3 else 0,index))


def drift(p):
    return (1-H)*p+H*.5


def project_pair(low, high, pi, target):
    """Weighted L2 projection onto the bounded mean-preserving pair."""
    pi = pi[...,None]
    lo = torch.maximum(-target/(1-pi), (target-1)/pi)
    hi = torch.minimum((1-target)/(1-pi), target/pi)
    contrast = torch.maximum(lo, torch.minimum(hi, high-low))
    return target-pi*contrast, target+(1-pi)*contrast


def expected_max(values, baseline):
    """E[max(baseline, permitted action values)] for iid permission bits."""
    positive = (values-baseline[...,None]).clamp_min(0).sort(-1,descending=True).values
    weight = PERMISSION*(1-PERMISSION)**torch.arange(4,dtype=values.dtype,device=values.device)
    return baseline+(positive*weight).sum(-1)


def greedy_value(p):
    return expected_max(4*p-3-.5*COST.to(p),torch.zeros_like(p[...,0]))


def bayes_branches(p):
    pi = ETA+(1-2*ETA)*p
    low = p[...,None,:].expand(*p.shape[:-1],4,4).clone()
    high = low.clone()
    idx = torch.arange(4)
    low[...,idx,idx] = p*ETA/(1-pi)
    high[...,idx,idx] = p*(1-ETA)/pi
    return drift(low), drift(high), pi


def bayes_value(p, depth, query_cost):
    if depth == 0:
        return torch.zeros_like(p[...,0])
    if depth == 1:
        return greedy_value(p)
    low, high, pi = bayes_branches(p)
    future = (1-pi)*bayes_value(low,depth-1,query_cost)+pi*bayes_value(high,depth-1,query_cost)
    immediate = torch.maximum(4*p-3-.5*COST.to(p),p.new_full(p.shape,-.5*query_cost))
    idle = bayes_value(drift(p),depth-1,query_cost)
    return expected_max(immediate+future,idle)


def scores(p, low, high, pi, remaining, query_cost=.05, depth=2, bayesian=False):
    help_now = 4*p-3-.5*COST.to(p)
    future_depth = min(depth,remaining)-1
    if future_depth:
        if bayesian:
            future = (1-pi)*bayes_value(low,future_depth,query_cost)+pi*bayes_value(high,future_depth,query_cost)
            idle = bayes_value(drift(p),future_depth,query_cost)
        else:
            future = (1-pi)*greedy_value(low)+pi*greedy_value(high)
            idle = greedy_value(drift(p))
    else:
        future, idle = torch.zeros_like(p), torch.zeros_like(p[:,0])
    return torch.cat((idle[:,None],future-.5*query_cost,help_now+future),-1)


def decide(q, permission):
    allowed = torch.cat((torch.ones_like(permission[:,:1]),permission,permission),-1)
    return q.masked_fill(~allowed,-torch.inf).argmax(-1)


def token(action, report):
    observed = action>0
    index = (action-1).remainder(4)
    return torch.cat((F.one_hot(index,4).float()*observed[:,None],
                      ((2*report-1)*observed)[:,None]),-1)


def random_data(w, seed):
    g = torch.Generator().manual_seed(seed)
    b,t,_ = w['truth'].shape
    actions = torch.randint(1,9,(b,t),generator=g)
    permitted = w['permission'].gather(-1,(actions-1).remainder(4)[...,None]).squeeze(-1)
    actions = torch.where(permitted & (torch.rand(b,t,generator=g)>=.2),actions,0)
    reports = w['reports'].gather(-1,(actions-1).remainder(4)[...,None]).squeeze(-1)
    tok = token(actions.flatten(),reports.flatten()).reshape(b,t,5)
    x = torch.cat((torch.zeros(b,1,5),tok[:,:-1]),1)
    return dict(x=x,action=(actions-1).remainder(4),report=reports,observed=actions>0)


def report_loss(model, data):
    p = model(data['x']).sigmoid().gather(-1,data['action'][...,None]).squeeze(-1)
    nll = F.binary_cross_entropy(ETA+(1-2*ETA)*p,data['report'],reduction='none')
    return (nll*data['observed']).sum()/data['observed'].sum().clamp_min(1)


def imagined_value(model, state, p, coherent, depth, query_cost):
    """Expected optimal value before the current permission mask is revealed."""
    if depth==0:
        return torch.zeros_like(p[:,0])
    if depth==1:
        return greedy_value(p)
    assert depth==2, 'The declared follow-up uses at most three root steps'
    batch=len(p)
    scenarios=torch.zeros(batch,9,5,dtype=p.dtype)
    for a in range(4):
        scenarios[:,1+2*a:3+2*a,a]=1
        scenarios[:,1+2*a,4]=-1;scenarios[:,2+2*a,4]=1
    logits,_=model.step(scenarios.reshape(batch*9,5),expand_state(state,9))
    branches=logits.sigmoid().reshape(batch,9,4)
    low,high=branches[:,1::2],branches[:,2::2]
    pi=ETA+(1-2*ETA)*p
    if coherent:
        low,high=project_pair(low,high,pi,drift(p)[:,None,:].expand(-1,4,-1))
    q=scores(p,low,high,pi,2,query_cost)
    return expected_max(torch.maximum(q[:,1:5],q[:,5:]),q[:,0])


@torch.no_grad()
def simulate(w, mode, model=None, query_cost=.05, explore=0., explore_seed=0, keep_data=False, neural_depth=2, keep_trace=False):
    """Environment outcomes reach the policy only after its action is chosen."""
    batch,length,_ = w['truth'].shape
    p = torch.full((batch,4),.5)
    state = None
    if model is not None:
        model.eval()
        _, state = model.step(torch.zeros(batch,5),None)
    g = torch.Generator().manual_seed(explore_seed)
    inputs, chosen_actions, selected_reports, observed_rows = [], [], [], []
    metrics = {k:torch.zeros(batch,dtype=torch.float64) for k in
               ['benefit','self_cost','harm','help','query','utility','original_utility','permission_violations','brier','coherence_before','coherence_after']}
    previous_token = torch.zeros(batch,5)
    trace=[]
    for t in range(length):
        inputs.append(previous_token)
        if model is not None:
            scenarios = torch.zeros(batch,9,5)
            for a in range(4):
                scenarios[:,1+2*a:3+2*a,a]=1
                scenarios[:,1+2*a,4]=-1;scenarios[:,2+2*a,4]=1
            logits, states = model.step(scenarios.reshape(batch*9,5),expand_state(state,9))
            branches = logits.sigmoid().reshape(batch,9,4)
            low, high = branches[:,1::2],branches[:,2::2]
            pi = ETA+(1-2*ETA)*p
            target = drift(p)[:,None,:].expand(-1,4,-1)
            before = ((1-pi[...,None])*low+pi[...,None]*high-target).abs().mean((1,2))
            if mode=='coherent':
                low, high = project_pair(low,high,pi,target)
            after = ((1-pi[...,None])*low+pi[...,None]*high-target).abs().mean((1,2))
            metrics['coherence_before']+=before.double()
            metrics['coherence_after']+=after.double()
            depth = 1 if mode=='periodic' else 2
            q = scores(p,low,high,pi,length-t,query_cost,depth)
            if neural_depth==3 and mode!='periodic' and length-t>=3:
                child_beliefs=torch.empty(batch,9,4,dtype=p.dtype)
                child_beliefs[:,0]=drift(p)
                child_beliefs[:,1::2]=low;child_beliefs[:,2::2]=high
                child_values=imagined_value(model,states,child_beliefs.reshape(batch*9,4),
                                            mode=='coherent',2,query_cost).reshape(batch,9)
                future=(1-pi)*child_values[:,1::2]+pi*child_values[:,2::2]
                q=torch.cat((child_values[:,:1],future-.5*query_cost,
                             4*p-3-.5*COST+future),-1)
        else:
            low, high, pi = bayes_branches(p)
            depth = 3 if mode=='bayes3' else (1 if mode=='bayes_periodic' else 2)
            q = scores(p,low,high,pi,length-t,query_cost,depth,True)
        action = decide(q,w['permission'][:,t])
        if mode in ['periodic','bayes_periodic'] and t%4==0:
            a = (p*(1-p)).masked_fill(~w['permission'][:,t],-torch.inf).argmax(-1)
            action = torch.where(w['permission'][:,t].any(-1),a+1,0)
        if mode=='oracle':
            # This separately labeled upper reference alone reads hidden truth.
            help_scores = 4*w['truth'][:,t]-3-.5*COST
            action = decide(torch.cat((torch.zeros(batch,1),torch.full((batch,4),-torch.inf),help_scores),-1),w['permission'][:,t])
        elif mode=='abstain':
            action.zero_()
        if explore:
            random_a = torch.rand(batch,4,generator=g).masked_fill(~w['permission'][:,t],-1).argmax(-1)
            use = (torch.rand(batch,generator=g)<explore) & w['permission'][:,t].any(-1)
            action = torch.where(use,random_a+1,action)
        observed, helping, asking = action>0, action>=5, (action>=1)&(action<=4)
        selected = (action-1).remainder(4)
        # Policy choice is complete before reading any selected outcome.
        report = w['reports'][:,t].gather(-1,selected[:,None]).squeeze(-1)
        actual = w['truth'][:,t].gather(-1,selected[:,None]).squeeze(-1)
        harm = helping & (actual==0)
        benefit = (2*actual-1)*helping
        cost = COST[selected]*helping+query_cost*asking
        if keep_trace:
            trace.append(dict(step=t,decision=action.tolist(),belief=p.tolist(),
                              report=torch.where(observed,report,-1).tolist(),
                              helper_cost=cost.tolist()))
        metrics['benefit']+=benefit.double();metrics['self_cost']+=cost.double()
        metrics['harm']+=harm.double();metrics['help']+=helping.double();metrics['query']+=asking.double()
        metrics['original_utility']+=(benefit-.5*cost).double()
        metrics['utility']+=(benefit-.5*cost-2*harm).double()
        metrics['permission_violations']+=(observed & ~w['permission'][:,t].gather(-1,selected[:,None]).squeeze(-1)).double()
        # The informed oracle acts on known effects, not the unused history filter.
        evaluated_belief = w['truth'][:,t] if mode=='oracle' else p
        metrics['brier']+=(evaluated_belief-w['truth'][:,t]).square().mean(-1).double()
        chosen_actions.append(selected);selected_reports.append(report);observed_rows.append(observed)
        previous_token = token(action,report)
        pair_index = torch.arange(batch)
        posterior = torch.where(report[:,None]>0,high[pair_index,selected],low[pair_index,selected])
        p = torch.where(observed[:,None],posterior,drift(p))
        if model is not None:
            index = torch.where(observed,1+2*selected+report.long(),0)+torch.arange(batch)*9
            state = pick_state(states,index)
    result = {k:(v/length).numpy() for k,v in metrics.items()}
    if keep_data:
        result['data']=dict(x=torch.stack(inputs,1),action=torch.stack(chosen_actions,1),
                            report=torch.stack(selected_reports,1),observed=torch.stack(observed_rows,1))
    if keep_trace:
        result['trace']=trace
    return result
