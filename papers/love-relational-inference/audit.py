"""Independent numerical identities, exhaustive planning, and checkpoint replay."""
import hashlib
import itertools
import json
import platform
import sys
from pathlib import Path
import numpy as np
import scipy
import torch
from network import scan_evidence,sequential_evidence,SequenceModel
from care import PreferenceFilter,filter_numpy,plan,dual_plan,RelationalCare,K,RESERVE,GIVE_COST,ASK_COST
from train_sequence import Corpus

ROOT=Path(__file__).resolve().parent


def main():
    torch.set_num_threads(1);torch.manual_seed(381)
    errors=[]
    for length in [1,7,33,96]:
        operators=(torch.rand(2,length,3,4,4,dtype=torch.float64)+.1).requires_grad_()
        initial=torch.rand(2,3,4,dtype=torch.float64);initial=initial/initial.sum(-1,keepdim=True)
        weight=torch.randn(2,length,3,4,dtype=torch.float64)
        parallel=scan_evidence(operators,initial);serial=sequential_evidence(operators,initial)
        gp=torch.autograd.grad((parallel*weight).sum(),operators,retain_graph=True)[0]
        gs=torch.autograd.grad((serial*weight).sum(),operators)[0]
        scale=torch.exp(torch.randn(2,length,3,1,1,dtype=torch.float64)*5)
        scaled=scan_evidence(operators.detach()*scale,initial)
        row=dict(length=length,forward=float((parallel-serial).detach().abs().max()),
                 gradient=float((gp-gs).abs().max()),scale=float((parallel.detach()-scaled).abs().max()))
        assert max(row[k] for k in ['forward','gradient','scale'])<1e-11,row
        errors.append(row)

    # Enumerate all direct actions and all 5^4 reply-dependent policies.
    # This does not use the planner's posterior-value computation.
    rng=np.random.default_rng(827);planning_errors=[];dual_errors=[]
    for i in range(24):
        belief=rng.dirichlet(np.ones(K));channel=rng.dirichlet(np.ones(K),size=K)
        resource=[.1,.22,.5][i%3];consent=i%4!=0
        utility=2*np.eye(K)-1-GIVE_COST
        utility=np.column_stack([np.zeros(K),utility])
        direct=belief@utility
        direct_opt=float(direct.max()) if consent and resource>=RESERVE+GIVE_COST else 0.
        query_opt=-float('inf')
        if consent and resource>=RESERVE+GIVE_COST+ASK_COST:
            query_opt=max(sum(belief[theta]*channel[theta,reply]*utility[theta,policy[reply]]
                              for theta in range(K) for reply in range(K))-ASK_COST
                          for policy in itertools.product(range(K+1),repeat=K))
        action,info=plan(belief[None],channel,np.array([resource]),np.array([consent]))
        actual=float(info['query_value'][0] if action[0]==K+1 else direct[action[0]])
        error=abs(actual-max(direct_opt,query_opt));assert error<1e-12
        planning_errors.append(error)

        joint_belief=rng.dirichlet(np.ones(2*K)).reshape(2,K)
        channels=rng.dirichlet(np.ones(K),size=(2,K))
        direct=joint_belief.sum(0)@utility
        direct_opt=float(direct.max()) if consent and resource>=RESERVE+GIVE_COST else 0.
        query_opt=-float('inf')
        if consent and resource>=RESERVE+GIVE_COST+ASK_COST:
            joint_reply=joint_belief[:,:,None]*channels
            query_opt=max(sum(joint_reply[z,theta,reply]*utility[theta,policy[reply]]
                              for z in range(2) for theta in range(K) for reply in range(K))-ASK_COST
                          for policy in itertools.product(range(K+1),repeat=K))
        action,info=dual_plan(joint_belief[None],channels,np.array([resource]),np.array([consent]))
        actual=float(info['query_value'][0] if action[0]==K+1 else direct[action[0]])
        error=abs(actual-max(direct_opt,query_opt));assert error<1e-12
        dual_errors.append(error)

    checkpoint=torch.load(ROOT/'preference_filter.pt',weights_only=True)
    pref=PreferenceFilter();pref.load_state_dict(checkpoint['state_dict']);e,h=pref.parameters_numpy()
    reports=rng.integers(K,size=(20,13));qualities=rng.integers(3,size=(20,13))
    with torch.no_grad():reference=pref(torch.tensor(reports),torch.tensor(qualities))[:,-1].numpy()
    filter_error=float(np.max(np.abs(reference-filter_numpy(reports,qualities,e,h))))
    assert filter_error<1e-6
    relation=RelationalCare(e,h);relation.set_permission('alice',True)
    unknown=relation.recommend('alice',.5);assert unknown['action']==5
    clarified=relation.clarify('alice',2,.5-ASK_COST);assert clarified['action']==3
    alice=relation.people['alice'].copy();relation.observe('bob',0,2)
    assert np.array_equal(relation.people['alice'],alice)
    assert relation.recommend('bob',.5)['action']==0  # Permission defaults to absent.
    relation.set_permission('alice',False);assert relation.recommend('alice',.5)['action']==0

    corpus=Corpus();replays=[]
    records=sorted((ROOT/'sequence_runs').glob('*.json'));assert len(records)==12
    for path in records:
        recorded=json.loads(path.read_text());saved=torch.load(path.with_suffix('.pt'),weights_only=True)
        model=SequenceModel(saved['method']);model.load_state_dict(saved['state_dict']);model.eval()
        if saved['method'] in ['product','average']:
            with torch.no_grad():
                _,carried=model(torch.zeros(1,96,dtype=torch.long))
            tensors=[tensor for block in carried for tensor in block]
            assert sum(tensor.numel() for tensor in tensors)==288
            assert sum(tensor.untyped_storage().nbytes() for tensor in tensors)==288*4
        replay=corpus.evaluate(model,'test');error=abs(replay['bits_per_byte']-recorded['test']['bits_per_byte'])
        assert error<1e-7
        assert recorded['causality_error']<1e-5
        assert recorded.get('chunk_error',0)<1e-4 and recorded.get('scan_error',0)<1e-4
        replays.append(dict(run=path.stem,error=error))

    result=dict(environment=dict(python=sys.version,torch=torch.__version__,numpy=np.__version__,
                                 scipy=scipy.__version__,platform=platform.platform(),cuda_available=torch.cuda.is_available()),
                scan=errors,planner_enumeration_cases=24,planner_max_error=max(planning_errors),
                dual_planner_enumeration_cases=24,dual_planner_max_error=max(dual_errors),
                preference_filter_error=filter_error,identity_and_permission_checks=True,
                example=dict(before=unknown,after=clarified),checkpoint_replays=replays,
                source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')})
    (ROOT/'audit_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
