"""Check outcome inference, expanded planning, isolation, and experiment replay."""
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
import torch
from care import PreferenceFilter,K,RESERVE,GIVE_COST,ASK_COST
from feedback_care import OutcomeCare,channel_bank,experiment
from refine_sequence import make_model
from train_sequence import Corpus

ROOT=Path(__file__).resolve().parent


def main():
    torch.set_num_threads(1);rng=np.random.default_rng(22918)
    model=PreferenceFilter();model.load_state_dict(torch.load(ROOT/'preference_filter.pt',weights_only=True)['state_dict'])
    learned,hazard=model.parameters_numpy();channels,prior=channel_bank(learned)
    agent=OutcomeCare(channels,prior,hazard,2)
    agent.begin();agent.observe(np.array([0,1]),np.array([2,1]))
    original=agent.belief.copy()
    agent.outcome(np.array([1,0]),np.array([False,True]))
    likelihood=np.array([.02,.98,.98,.98])
    expected=original[0]*likelihood
    expected/=expected.sum()
    assert np.max(np.abs(agent.belief[0]-expected))<1e-13
    assert np.array_equal(agent.belief[1],original[1])
    before=agent.belief.copy()
    agent.reply(np.array([2,3]),np.array([False,False]))
    agent.binary_reply(np.array([2,3]),np.array([True,False]),np.array([False,False]))
    assert np.array_equal(agent.belief,before)
    mass=agent.belief.sum(-1);agent.end();agent.begin()
    assert np.max(np.abs(agent.belief-mass[:,:,None]/K))<1e-13

    # Under exact symmetric emissions, all global label permutations have equal
    # report likelihood for uniform latent state and permutation-invariant dynamics.
    from care import emission,RATES
    symmetric=channel_bank(emission(RATES))[0][:24]
    symmetric_agent=OutcomeCare(symmetric,np.ones(24)/24,.06,1)
    for report,quality in [(0,2),(2,1),(0,0),(1,2),(3,1)]:
        symmetric_agent.observe(np.array([report]),np.array([quality]))
    assert np.max(np.abs(symmetric_agent.belief.sum(-1)-1/24))<1e-13
    symmetric_agent.outcome(np.array([1]),np.array([False]))
    assert np.ptp(symmetric_agent.belief.sum(-1))>1e-5

    # Exhaustively enumerate every response-dependent policy for report queries
    # (5^4) and each binary question (5^2), independently of posterior maximization.
    errors=[]
    utility=np.column_stack([np.zeros(K),2*np.eye(K)-1-GIVE_COST])
    for case in range(16):
        bank=rng.dirichlet(np.ones(K),size=(3,3,K))
        b=rng.dirichlet(np.ones(3*K)).reshape(3,K)
        policy=OutcomeCare(bank,np.ones(3)/3,.06,1);policy.belief=b[None]
        resource=[.1,.22,.5,.5][case%4];consent=case%5!=0;allow=case%3!=0
        direct=b.sum(0)@utility
        values=np.full(10,-np.inf);values[0]=0
        if consent and resource>=RESERVE+GIVE_COST and allow:values[1:5]=direct[1:]
        if consent and resource>=RESERVE+GIVE_COST+ASK_COST:
            report_joint=b[:,:,None]*bank[:,2]
            if allow:
                values[5]=max(sum(report_joint[z,i,y]*utility[i,actions[y]]
                                  for z in range(3) for i in range(K) for y in range(K))-ASK_COST
                              for actions in itertools.product(range(5),repeat=4))
            for category in range(K):
                yes=.02+.96*(np.arange(K)==category)
                joint=b.sum(0)[:,None]*np.stack([1-yes,yes],-1)
                values[6+category]=max(sum(joint[i,y]*utility[i,actions[y]]
                                           for i in range(K) for y in range(2))-ASK_COST
                                       for actions in itertools.product(range(5),repeat=2))
        action,_=policy.recommend(np.array([resource]),np.array([consent]),True,direct_allowed=np.array([allow]))
        error=abs(values[action[0]]-values.max());assert error<1e-12
        errors.append(error)

    replays=[]
    for name,queries in [('feedback_results',False),('feedback_query_results',True)]:
        recorded=json.loads((ROOT/f'{name}.json').read_text())
        for scenario in recorded['summary']:
            rows=experiment(0,scenario,learned,hazard,binary_queries=queries)
            for row in rows:
                old=next(r for r in recorded['rows'] if r['seed']==0 and r['scenario']==scenario and r['method']==row['method'])
                error=abs(old['overall']['welfare']-row['overall']['welfare']);assert error<1e-13
                replays.append(dict(experiment=name,scenario=scenario,method=row['method'],error=error))
        assert all(v['violation_rate']==0 for row in recorded['rows'] for v in row['rounds'])
    # New readouts retain the original causal recurrence; replay pilot validation.
    corpus=Corpus();pilots=[]
    for path in sorted((ROOT/'refinement_runs').glob('pilot-*.json')):
        record=json.loads(path.read_text());assert 'test' not in record
        saved=torch.load(path.with_suffix('.pt'),weights_only=True)
        lm=make_model(saved['variant']);lm.load_state_dict(saved['state_dict']);lm.eval()
        replay=corpus.evaluate(lm,'validation')
        error=abs(replay['bits_per_byte']-record['validation']['bits_per_byte']);assert error<1e-7
        assert record['chunk_error']<1e-4 and record['scan_error']<1e-4
        with torch.no_grad():
            x=torch.randint(256,(1,32));y=x.clone();y[:,16:]=(y[:,16:]+31)%256
            a=lm(x)[0];b=lm(y)[0]
            assert (a[:,:16]-b[:,:16]).abs().max().item()<1e-5
        pilots.append(dict(variant=saved['variant'],validation_replay_error=error))
    result=dict(outcome_update=True,identity_isolation=True,unasked_replies_ignored=True,
                permutation_nonidentifiability=True,outcome_breaks_symmetry=True,
                planner_cases=16,planner_max_error=max(errors),episode_replays=replays,pilot_replays=pilots,
                source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [ROOT/'feedback_care.py',ROOT/'refine_sequence.py',ROOT/'audit_feedback.py']})
    (ROOT/'feedback_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='episode_replays'},indent=2))


if __name__=='__main__':main()
