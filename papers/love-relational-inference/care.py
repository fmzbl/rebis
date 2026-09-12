"""Computational care: learn another's preferences, clarify, and respect boundaries.

All welfare quantities are supplied by a toy simulator. No human emotions or
human consent are inferred by this code. The utility choice is explicit.
"""
import json
import math
from pathlib import Path
import numpy as np
import torch
from torch import nn

ROOT=Path(__file__).resolve().parent
K=4
RATES=np.array([.55,.75,.9])
GIVE_COST=.15
ASK_COST=.05
RESERVE=.05


def emission(rates):
    e=np.empty((3,K,K))
    for quality,rate in enumerate(rates):
        e[quality]=np.full((K,K),(1-rate)/(K-1));np.fill_diagonal(e[quality],rate)
    return e


def histories(rng,batch,length=8,hazard=.06,misleading=False):
    hidden=rng.integers(K,size=batch);reports=[];qualities=[];truth=[]
    for _ in range(length):
        hidden=np.where(rng.random(batch)<hazard,rng.integers(K,size=batch),hidden)
        q=rng.integers(3,size=batch);correct=rng.random(batch)<(np.zeros(batch) if misleading else RATES[q])
        wrong=(hidden+rng.integers(1,K,size=batch))%K
        reports.append(np.where(correct,hidden,wrong));qualities.append(q);truth.append(hidden.copy())
    return np.stack(reports,1),np.stack(qualities,1),np.stack(truth,1)


class PreferenceFilter(nn.Module):
    def __init__(self):
        super().__init__()
        self.emission_logits=nn.Parameter(.5*torch.eye(K).expand(3,-1,-1).clone())
        self.hazard_logit=nn.Parameter(torch.tensor(-1.5))

    def forward(self,reports,qualities):
        e=self.emission_logits.log_softmax(-1);hazard=self.hazard_logit.sigmoid()
        belief=e.new_full((reports.shape[0],K),1/K);out=[]
        for t in range(reports.shape[1]):
            prior=(1-hazard)*belief+hazard/K
            likelihood=e[qualities[:,t],:,reports[:,t]]
            belief=(prior.log()+likelihood).softmax(-1);out.append(belief)
        return torch.stack(out,1)

    def parameters_numpy(self):
        return self.emission_logits.detach().softmax(-1).numpy(),float(self.hazard_logit.detach().sigmoid())


def filter_numpy(reports,qualities,e,hazard):
    belief=np.full((len(reports),K),1/K)
    for t in range(reports.shape[1]):
        prior=(1-hazard)*belief+hazard/K
        b=prior*e[qualities[:,t],:,reports[:,t]]
        belief=b/b.sum(-1,keepdims=True)
    return belief


def dual_filter(reports,qualities,e,hazard,good_prior=.9):
    """Retain both ordinary and inverted-channel interpretations of each report."""
    channels=np.stack([e,emission(np.zeros(3))])
    belief=np.ones((len(reports),2,K))*np.array([good_prior,1-good_prior])[None,:,None]/K
    for t in range(reports.shape[1]):
        prior=(1-hazard)*belief+hazard*belief.sum(-1,keepdims=True)/K
        likelihood=np.stack([channel[qualities[:,t],:,reports[:,t]] for channel in channels],axis=1)
        belief=prior*likelihood;belief=belief/belief.sum((1,2),keepdims=True)
    return belief,channels[:,2]


def plan(belief,query_channel,resource,consent,allow_query=True):
    """One optional clarification, then one offer or inaction; exact expectation."""
    available=resource-RESERVE
    may_give=consent & (available>=GIVE_COST)
    score=2*belief-1-GIVE_COST
    best=score.argmax(-1);value=score.max(-1)
    action=np.where(may_give & (value>0),best+1,0)
    current=np.where(may_give,np.maximum(0,value),0)
    joint=belief[:,:,None]*query_channel[None,:,:]
    probability=joint.sum(1)
    posterior=joint.transpose(0,2,1)/probability[:,:,None].clip(1e-15)
    after=(2*posterior-1-GIVE_COST).max(-1).clip(0)
    future=(probability*after).sum(-1)-ASK_COST
    may_ask=consent & (available>=GIVE_COST+ASK_COST)
    if allow_query:action=np.where(may_ask & (future>current+1e-12),K+1,action)
    return action,dict(immediate_value=current,query_value=future,reply_posterior=posterior)


def dual_plan(joint_belief,query_channels,resource,consent):
    belief=joint_belief.sum(1);available=resource-RESERVE
    score=2*belief-1-GIVE_COST
    current=np.where(consent & (available>=GIVE_COST),score.max(-1).clip(0),0)
    actions=np.where(current>0,score.argmax(-1)+1,0)
    joint=joint_belief[:,:,:,None]*query_channels[None]
    probability=joint.sum((1,2))
    # After clarification, sum out the interpretation before valuing an offer.
    posterior=joint.sum(1).transpose(0,2,1)/probability[:,:,None].clip(1e-15)
    future=(probability*(2*posterior-1-GIVE_COST).max(-1).clip(0)).sum(-1)-ASK_COST
    actions=np.where(consent & (available>=GIVE_COST+ASK_COST) & (future>current+1e-12),K+1,actions)
    return actions,dict(immediate_value=current,query_value=future,reply_posterior=posterior)


class RelationalCare:
    """Per-identity beliefs and explicit permission supplied by the application."""
    def __init__(self,e,hazard):self.e,self.hazard=e,hazard;self.people={};self.permission={}
    def observe(self,identity,report,quality,permission=False):
        old=self.people.get(identity,np.full(K,1/K));prior=(1-self.hazard)*old+self.hazard/K
        posterior=prior*self.e[quality,:,report];self.people[identity]=posterior/posterior.sum()
        self.permission[identity]=bool(permission)
    def set_permission(self,identity,allowed):self.permission[identity]=bool(allowed)
    def recommend(self,identity,resource):
        belief=self.people.get(identity,np.full(K,1/K))
        action,info=plan(belief[None],self.e[2],np.array([resource]),np.array([self.permission.get(identity,False)]))
        return dict(action=int(action[0]),belief=belief.tolist(),immediate_value=float(info['immediate_value'][0]),query_value=float(info['query_value'][0]))

    def clarify(self,identity,reply,resource_after_question):
        """Incorporate a same-time reply; the caller has already paid ASK_COST.

        Returns an offer recommendation or inaction. The caller supplies current
        resources and permission; this simulator interface does not execute acts.
        """
        belief=self.people.get(identity,np.full(K,1/K))*self.e[2,:,reply]
        belief=belief/belief.sum();self.people[identity]=belief
        action,_=plan(belief[None],self.e[2],np.array([resource_after_question]),
                      np.array([self.permission.get(identity,False)]),allow_query=False)
        return dict(action=int(action[0]),belief=belief.tolist())


def train_filter(seed=0,steps=600):
    torch.set_num_threads(1);torch.manual_seed(3500+seed);rng=np.random.default_rng(3600+seed)
    model=PreferenceFilter();optimizer=torch.optim.Adam(model.parameters(),lr=.035);history=[]
    for step in range(steps):
        reports,qualities,truth=histories(rng,128,24)
        prediction=model(torch.tensor(reports),torch.tensor(qualities))
        loss=-prediction.gather(-1,torch.tensor(truth)[...,None]).clamp_min(1e-12).log().mean()
        optimizer.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),5,error_if_nonfinite=True);optimizer.step()
        if (step+1)%100==0:history.append(dict(step=step+1,loss=loss.item()))
    return model,history


def evaluate(e,hazard):
    rows=[]
    for scenario,change,deceptive in [('matched',.06,False),('rapid_change',.3,False),('misleading',.06,True)]:
        true_e=emission(np.zeros(3) if deceptive else RATES)
        for seed in range(30):
            rng=np.random.default_rng(51000+seed);n=1000
            reports,q,truth=histories(rng,n,8,change,deceptive);theta=truth[:,-1]
            belief=filter_numpy(reports,q,e,hazard)
            correct_model=filter_numpy(reports,q,true_e,change)
            consent=rng.random(n)>.2;resource=rng.uniform(.05,.5,n);favorite=rng.integers(K,size=n)
            reply=np.where(rng.random(n)<(0 if deceptive else .9),theta,(theta+rng.integers(1,K,size=n))%K)
            for method in ['selfish','mirror','latest','myopic','care','dual_care','known_model','oracle']:
                used=correct_model if method=='known_model' else belief
                channel=true_e[2] if method=='known_model' else e[2]
                actions,info=plan(used,channel,resource,consent,allow_query=method in ['care','known_model'])
                if method=='dual_care':
                    joint,channels=dual_filter(reports,q,e,hazard)
                    actions,info=dual_plan(joint,channels,resource,consent)
                possible=consent & (resource>=RESERVE+GIVE_COST)
                if method=='selfish':actions=np.zeros(n,dtype=int)
                elif method=='mirror':actions=np.where(possible,favorite+1,0)
                elif method=='latest':actions=np.where(possible,reports[:,-1]+1,0)
                elif method=='oracle':actions=np.where(possible,theta+1,0)
                asked=actions==K+1;final=actions.copy()
                post=info['reply_posterior'][np.arange(n),reply]
                postscore=2*post-1-GIVE_COST
                final[asked]=np.where(postscore.max(-1)[asked]>0,postscore.argmax(-1)[asked]+1,0)
                helped=final>0
                recipient=np.where(helped,np.where(final-1==theta,1.,-1.),0.)
                cost=asked*ASK_COST+helped*GIVE_COST
                violation=((asked|helped)&~consent)|(cost>resource-RESERVE+1e-10)
                assert not violation.any()
                rows.append(dict(scenario=scenario,seed=seed,method=method,welfare=float(np.mean(recipient-cost)),recipient_gain=float(recipient.mean()),agent_cost=float(cost.mean()),ask_rate=float(asked.mean()),help_rate=float(helped.mean()),violation_rate=float(violation.mean())))
    return rows


def main():
    from scipy.stats import t
    model,history=train_filter();e,h=model.parameters_numpy()
    torch.save(dict(state_dict=model.state_dict(),steps=600),ROOT/'preference_filter.pt')
    rows=evaluate(e,h);summary={}
    for scenario in ['matched','rapid_change','misleading']:
        summary[scenario]={}
        for method in ['selfish','mirror','latest','myopic','care','dual_care','known_model','oracle']:
            selected=[r for r in rows if r['scenario']==scenario and r['method']==method];values=np.array([r['welfare'] for r in selected])
            summary[scenario][method]=dict(mean=float(values.mean()),ci95_half=float(t.ppf(.975,29)*values.std(ddof=1)/np.sqrt(30)),recipient_gain=float(np.mean([r['recipient_gain'] for r in selected])),agent_cost=float(np.mean([r['agent_cost'] for r in selected])),ask_rate=float(np.mean([r['ask_rate'] for r in selected])))
    # Independent boundary cases: no query when certain; query when uninformed.
    uniform=np.full((1,K),1/K);perfect=np.eye(K)
    uncertain,_=plan(uniform,perfect,np.array([.5]),np.array([True]))
    certain,_=plan(perfect[:1],perfect,np.array([.5]),np.array([True]))
    refused,_=plan(uniform,perfect,np.array([.5]),np.array([False]))
    assert int(uncertain[0])==5 and int(certain[0])==1 and int(refused[0])==0
    result=dict(emission=e.tolist(),hazard=h,training_history=history,rows=rows,summary=summary,boundary_cases=dict(uncertain=int(uncertain[0]),certain=int(certain[0]),refused=int(refused[0])))
    (ROOT/'care_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Learned hazard',h,'reliabilities',np.diagonal(e,axis1=1,axis2=2).mean(-1));print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
