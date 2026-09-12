"""Repeated assistance with action-conditioned outcome feedback.

Feedback says whether the selected offer helped. It does not reveal the latent
preference after an unsuccessful offer. All welfare values are simulator values.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
import torch
from scipy.stats import t
from care import K,RATES,RESERVE,GIVE_COST,ASK_COST,PreferenceFilter,emission,dual_plan

ROOT=Path(__file__).resolve().parent
METHODS=['inaction','fixed','veto','mixture','feedback','revisable','known_model']
SCENARIOS=['matched','inverted','permuted','switch','quality_shift','noisy_feedback']


def channel_bank(learned):
    """All global label permutations, an excluding channel, and uninformative noise."""
    permutations=list(itertools.permutations(range(K)))
    channels=np.stack([learned[:,:,np.argsort(p)] for p in permutations]+
                      [emission(np.zeros(3)),emission(np.full(3,1/K))])
    prior=np.array([.8]+[.1/23]*23+[.05,.05])
    assert np.allclose(channels.sum(-1),1) and np.isclose(prior.sum(),1)
    return channels,prior


class OutcomeCare:
    """Each batch row is a distinct recipient, with a persistent model posterior."""
    def __init__(self,channels,prior,hazard,recipients,revision=.0,feedback_error=.02):
        self.channels=np.asarray(channels);self.prior=np.asarray(prior)
        self.hazard,self.revision,self.feedback_error=hazard,revision,feedback_error
        self.mass=np.broadcast_to(self.prior,(recipients,len(prior))).copy()
        self.lookup=self.channels.transpose(1,3,0,2)
        self.belief=np.broadcast_to(self.mass[:,:,None]/K,(*self.mass.shape,K)).copy()
        self.rounds=0

    def begin(self):
        # A new preference episode; the recipient-specific channel belief persists.
        if self.rounds:self.mass=(1-self.revision)*self.mass+self.revision*self.prior
        self.belief=np.broadcast_to(self.mass[:,:,None]/K,(*self.mass.shape,K)).copy()
        self.rounds+=1

    def observe(self,report,quality):
        predicted=(1-self.hazard)*self.belief+self.hazard*self.belief.sum(-1,keepdims=True)/K
        posterior=predicted*self.lookup[quality,report]
        self.belief=posterior/posterior.sum((1,2),keepdims=True)

    def recommend(self,resource,consent,binary_queries=False,report_query=True,direct_allowed=None):
        actions,info=dual_plan(self.belief,self.channels[:,2],resource,consent)
        feasible=consent & (resource>=RESERVE+GIVE_COST+ASK_COST)
        if not report_query:
            immediate=2*self.belief.sum(1)-1-GIVE_COST
            actions=np.where(consent & (resource>=RESERVE+GIVE_COST) & (immediate.max(-1)>0),immediate.argmax(-1)+1,0)
        selected=np.where(actions==K+1,info['query_value'],info['immediate_value'])
        if direct_allowed is not None:
            actions=np.where(direct_allowed,actions,0)
            selected=np.where(direct_allowed,selected,0)
        if binary_queries:
            belief=self.belief.sum(1)
            for category in range(K):
                yes=self.feedback_error+(1-2*self.feedback_error)*(np.arange(K)==category)
                joint=belief[:,:,None]*np.stack([1-yes,yes],axis=-1)[None]
                probability=joint.sum(1)
                posterior=joint.transpose(0,2,1)/probability[:,:,None].clip(1e-30)
                value=(probability*(2*posterior-1-GIVE_COST).max(-1).clip(0)).sum(-1)-ASK_COST
                use=feasible & (value>selected+1e-12)
                actions=np.where(use,K+2+category,actions);selected=np.where(use,value,selected)
        return actions,info

    def reply(self,reply,asked):
        posterior=self.belief*self.lookup[np.full(len(reply),2),reply]
        posterior=posterior/posterior.sum((1,2),keepdims=True)
        self.belief=np.where(asked[:,None,None],posterior,self.belief)

    def outcome(self,action,success):
        # Only the binary success of the selected offer is available.
        match=(np.arange(K)[None,:]==(action-1)[:,None])
        likelihood=np.where(match==success[:,None],1-self.feedback_error,self.feedback_error)
        posterior=self.belief*likelihood[:,None,:]
        posterior=posterior/posterior.sum((1,2),keepdims=True)
        self.belief=np.where((action>0)[:,None,None],posterior,self.belief)

    def binary_reply(self,category,answer,asked):
        match=np.arange(K)[None,:]==category[:,None]
        likelihood=np.where(match==answer[:,None],1-self.feedback_error,self.feedback_error)
        posterior=self.belief*likelihood[:,None,:]
        posterior=posterior/posterior.sum((1,2),keepdims=True)
        self.belief=np.where(asked[:,None,None],posterior,self.belief)

    def end(self):
        self.mass=self.belief.sum(-1)


def true_channel(scenario,round_index,rounds):
    base=emission(RATES)
    rotated=base[:,:,np.argsort(np.roll(np.arange(K),-1))]
    if scenario=='inverted':return emission(np.zeros(3))
    if scenario in ['permuted','noisy_feedback']:return rotated
    if scenario=='switch':return base if round_index<rounds//2 else rotated
    if scenario=='quality_shift':
        return np.stack([base[q][:,np.argsort(np.roll(np.arange(K),-(q+1)))] for q in range(3)])
    return base


def generate(rng,scenario,n,round_index,rounds):
    channel=true_channel(scenario,round_index,rounds)
    theta=rng.integers(K,size=n);reports=[];qualities=[]
    for _ in range(8):
        theta=np.where(rng.random(n)<.06,rng.integers(K,size=n),theta)
        quality=rng.integers(3,size=n)
        distribution=channel[quality,theta]
        report=(rng.random(n)[:,None]>np.cumsum(distribution,-1)).sum(-1)
        reports.append(report);qualities.append(quality)
    reply=(rng.random(n)[:,None]>np.cumsum(channel[2,theta],-1)).sum(-1)
    resource=rng.uniform(.05,.5,size=n);consent=rng.random(n)>.2
    error=.25 if scenario=='noisy_feedback' else .02
    flip=rng.random(n)<error
    return np.stack(reports,1),np.stack(qualities,1),theta,reply,resource,consent,flip,channel


def experiment(seed,scenario,learned,hazard,n=128,rounds=40,binary_queries=False):
    rng=np.random.default_rng(63000+seed);bank,prior=channel_bank(learned)
    query_rng=np.random.default_rng(117000+seed)
    methods=METHODS+(['query_baseline'] if binary_queries else [])
    models={}
    for method in methods:
        if method in ['mixture','feedback','revisable']:
            models[method]=OutcomeCare(bank,prior,hazard,n,revision=.02 if method=='revisable' else 0)
        else:models[method]=OutcomeCare(learned[None],np.ones(1),hazard,n)
    good=np.full(n,9.);bad=np.ones(n);metrics={m:[] for m in methods}
    for round_index in range(rounds):
        reports,quality,theta,reply,resource,consent,flip,actual=generate(rng,scenario,n,round_index,rounds)
        query_error=.25 if scenario=='noisy_feedback' else .02
        binary_answers=(theta[:,None]==np.arange(K)[None,:])^(query_rng.random((n,K))<query_error)
        # The known-model ceiling sees the actual channel, but never the true state.
        models['known_model']=OutcomeCare(actual[None],np.ones(1),.06,n,feedback_error=query_error)
        for method,model in models.items():
            model.begin()
            if method!='query_baseline':
                for pos in range(8):model.observe(reports[:,pos],quality[:,pos])
            allowed=(good/(good+bad)>.575) if method=='veto' else None
            actions,info=model.recommend(resource,consent,binary_queries,
                                         report_query=method!='query_baseline',direct_allowed=allowed)
            if method=='inaction':actions[:]=0
            if method=='veto':actions=np.where((good/(good+bad)>.575)|(binary_queries & (actions>=K+2)),actions,0)
            report_asked=actions==K+1;binary_asked=actions>=K+2
            asked=report_asked|binary_asked
            model.reply(reply,report_asked)
            category=(actions-K-2).clip(0,K-1)
            model.binary_reply(category,binary_answers[np.arange(n),category],binary_asked)
            posterior=model.belief.sum(1)
            score=2*posterior-1-GIVE_COST
            final=np.where(asked,np.where(score.max(-1)>0,score.argmax(-1)+1,0),actions)
            offered=final>0;correct=final-1==theta
            gain=np.where(offered,np.where(correct,1.,-1.),0.)
            cost=ASK_COST*asked+GIVE_COST*offered
            violation=((asked|offered)&~consent)|(cost>resource-RESERVE+1e-10)
            assert not violation.any()
            success=correct^flip
            if method in ['feedback','revisable']:model.outcome(final,success)
            if method=='veto':
                good+=offered&success;bad+=offered&~success
            model.end()
            metrics[method].append(dict(welfare=float((gain-cost).mean()),recipient_gain=float(gain.mean()),
                                       agent_cost=float(cost.mean()),harm_rate=float((offered&~correct).mean()),
                                       help_rate=float(offered.mean()),ask_rate=float(asked.mean()),
                                       binary_query_rate=float(binary_asked.mean()),
                                       violation_rate=float(violation.mean())))
    return [dict(seed=seed,scenario=scenario,method=method,rounds=values,
                 overall={key:float(np.mean([r[key] for r in values])) for key in values[0]},
                 initial={key:float(np.mean([r[key] for r in values[:5]])) for key in values[0]},
                 final={key:float(np.mean([r[key] for r in values[-10:]])) for key in values[0]})
            for method,values in metrics.items()]


def main(seeds=20,n=128,rounds=40,binary_queries=False):
    torch.set_num_threads(1)
    fitted=PreferenceFilter();fitted.load_state_dict(torch.load(ROOT/'preference_filter.pt',weights_only=True)['state_dict'])
    learned,hazard=fitted.parameters_numpy()
    protocol=dict(seeds=list(range(seeds)),recipients_per_seed=n,rounds=rounds,reports_per_round=8,
                  channels='24 global label permutations plus excluding and uniform channels',
                  prior=[.8]+[.1/23]*23+[.05,.05],assumed_feedback_error=.02,
                  revision_probability=.02,methods=METHODS+(['query_baseline'] if binary_queries else []),scenarios=SCENARIOS,
                  feedback='binary success of selected offer only; absent after inaction',
                  information='same histories, potential replies, budgets, permission, and feedback flip random variables for every policy',
                  preference='independently initialized each round, redraw probability .06 within report history',
                  budget='fresh per-round resource, not a conserved balance across the relationship',
                  binary_queries=binary_queries,binary_query_cost=ASK_COST,
                  binary_query_error='same as outcome feedback: .02 normally, .25 in noisy_feedback',
                  query_baseline='ignores reports and asks one binary question if useful',
                  veto='low confidence vetoes direct offers and report queries; binary queries remain available')
    prefix='feedback_query' if binary_queries else 'feedback'
    (ROOT/f'{prefix}_protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    rows=[]
    for scenario in SCENARIOS:
        for seed in range(seeds):rows.extend(experiment(seed,scenario,learned,hazard,n,rounds,binary_queries))
        print('FINISHED',scenario,flush=True)
    summary={}
    for scenario in SCENARIOS:
        summary[scenario]={}
        for method in protocol['methods']:
            selected=[r for r in rows if r['scenario']==scenario and r['method']==method]
            stats={}
            for period in ['overall','initial','final']:
                values=np.array([r[period]['welfare'] for r in selected])
                stats[period]=dict(mean=float(values.mean()),ci95_half=float(t.ppf(.975,seeds-1)*values.std(ddof=1)/np.sqrt(seeds)))
            summary[scenario][method]=stats
    result=dict(protocol=protocol,rows=rows,summary=summary,
                source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['care.py','feedback_care.py']},
                checkpoint_sha256=hashlib.sha256((ROOT/'preference_filter.pt').read_bytes()).hexdigest())
    (ROOT/f'{prefix}_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--seeds',type=int,default=20)
    parser.add_argument('--recipients',type=int,default=128);parser.add_argument('--rounds',type=int,default=40)
    parser.add_argument('--binary-queries',action='store_true')
    args=parser.parse_args();main(args.seeds,args.recipients,args.rounds,args.binary_queries)
