"""Independent per-address forwarding and scope-boundary checks."""
import json,pathlib
import torch
from scoped_care import ScopedModel,episodes,report_loss,bayes
ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1);torch.manual_seed(910001)
    data=episodes(910002,batch=3,length=17,people=4)
    model=ScopedModel('scoped').double();d={k:v.double() if v.dtype==torch.float32 else v for k,v in data.items()}
    result=model(d);ref=[]
    for b in range(3):
        slots=[[torch.zeros(8,dtype=torch.float64) for _ in range(2)] for _ in range(4)];row=[]
        for t in range(17):
            o,a,op=[int(d[k][b,t]) for k in ['owner','action','operation']]
            if op>=2:slots[o]=[torch.zeros(8,dtype=torch.float64) for _ in range(2)]
            if op==1 and d['valid'][b,t]:slots[o][a]=torch.zeros(8,dtype=torch.float64)
            if d['valid'][b,t]:slots[o][a]=model.cell(d['report'][b,t].reshape(1),slots[o][a])
            qo,qa=[int(d[k][b,t]) for k in ['query_owner','query_action']]
            row.append(model.read(slots[qo][qa]).squeeze())
        ref.append(torch.stack(row))
    reference_error=float((result-torch.stack(ref)).abs().max().detach());assert reference_error<1e-12
    loss=report_loss(result,d);loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
    state=torch.randn(2,8,8,dtype=torch.float64)
    revised=model.advance(state,torch.tensor([1,2]),torch.tensor([0,1]),torch.ones(2,dtype=torch.long),
                          torch.tensor([-1.,1.],dtype=torch.float64),torch.ones(2,dtype=torch.bool))
    untouched=(revised-state).abs()
    untouched[0,2]=0;untouched[1,5]=0
    assert untouched.max()==0
    erased=model.advance(state,torch.tensor([1,2]),torch.tensor([0,1]),torch.tensor([2,3]),
                         torch.zeros(2,dtype=torch.float64),torch.zeros(2,dtype=torch.bool))
    assert erased[0,2:4].abs().max()==0 and erased[1,4:6].abs().max()==0
    # The oracle truth and query targets are never used as input fields.
    changed={k:v.clone() for k,v in d.items()};changed['truth']=1-changed['truth'];changed['target']=1-changed['target']
    assert torch.equal(model(changed),result)
    rows=[]
    for kind in ['scoped','global32','global128','transformer']:
        m=ScopedModel(kind).eval();p=m(data)
        future={k:v.clone() for k,v in data.items()};future['report'][:,10:]=-future['report'][:,10:]
        error=float((m(future)[:,:10]-p[:,:10]).abs().max().detach());assert error==0
        rows.append(dict(kind=kind,parameters=sum(x.numel() for x in m.parameters()),future_error=error))
    clean=episodes(910003,batch=8,length=13)
    corrupt=episodes(910003,batch=8,length=13,address_noise=.15)
    for key in clean:
        if key!='owner':assert torch.equal(clean[key],corrupt[key]),key
    # Enumerate the two possible states for a single revised commitment.
    prior=.5;observations=[1,1,-1];odds=1.
    for r in observations:odds*=9. if r==1 else 1/9
    expected=odds/(1+odds)
    single=episodes(910004,batch=1,length=3,people=1)
    single.update(owner=torch.zeros(1,3,dtype=torch.long),action=torch.zeros(1,3,dtype=torch.long),
                  operation=torch.tensor([[1,0,0]]),report=torch.tensor([observations],dtype=torch.float32),
                  valid=torch.ones(1,3,dtype=torch.bool),query_owner=torch.zeros(1,3,dtype=torch.long),
                  query_action=torch.zeros(1,3,dtype=torch.long))
    filter_error=abs(float(bayes(single)[0,-1])-expected);assert filter_error<1e-6
    out=dict(reference_error=reference_error,revision_cross_field_change=float(untouched.max().detach()),
             oracle_labels_not_inputs=True,bayes_enumeration_error=filter_error,models=rows,
             corruption_preserves_exogenous_world=True)
    (ROOT/'results/scope_verification.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))


if __name__=='__main__':main()
