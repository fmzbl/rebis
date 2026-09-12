"""Typed-event demo using the trained scoped checkpoint; no language parser."""
import hashlib,json,pathlib
import torch
from scoped_care import ScopedModel
ROOT=pathlib.Path(__file__).resolve().parents[1]


@torch.no_grad()
def main():
    torch.set_num_threads(1)
    checkpoint=ROOT/'checkpoints/scope_scoped_s0_n1200.pt'
    model=ScopedModel('scoped');model.load_state_dict(torch.load(checkpoint,weights_only=False)['model']);model.eval()
    state=torch.zeros(1,4,8);active=[True,True];trace=[]
    sequence=[('observe',0,0,1),('observe',0,1,1),('observe',1,0,1),('observe',1,1,-1),
              ('revise',0,0,-1),('withdraw',0,0,0),('rejoin',0,0,0),('observe',0,0,1)]
    opcodes=dict(observe=0,revise=1,withdraw=2,rejoin=3)
    for name,owner,action,report in sequence:
        before=state.clone();valid=(name in ['observe','revise']) and active[owner]
        values=[torch.tensor([x]) for x in [owner,action,opcodes[name],float(report),valid]]
        state=model.advance(state,*values)
        if name=='withdraw':active[owner]=False
        if name=='rejoin':active[owner]=True
        p=model.read(state).sigmoid().view(2,2)
        unaffected=[i for i in range(4) if i//2!=owner or (name in ['observe','revise'] and i%2!=action)]
        difference=float((state[:,unaffected]-before[:,unaffected]).abs().max());assert difference==0
        if name in ['withdraw','rejoin']:assert torch.count_nonzero(state[:,owner*2:owner*2+2])==0
        trace.append(dict(operation=name,participant=owner,action=action,report=report,
                          probabilities=p.tolist(),permission=list(active),
                          assist=((2*p-1-.1>0)&torch.tensor(active)[:,None]).tolist(),
                          maximum_unaffected_state_change=difference))
    out=dict(checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),trace=trace,
             meaning='Typed synthetic inputs with external permission, supplied identity and frozen shared weights; no claim of human empathy or training-data erasure.')
    (ROOT/'results/demo_scope.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))


if __name__=='__main__':main()
