import json,pathlib
import torch
from model import Model
torch.set_num_threads(1); torch.manual_seed(77); results=[]
with torch.no_grad():
 for task in ['care','language']:
  for kind in ['exchange','independent','reflection','gru']:
   width=28 if task=='care' and kind=='gru' else 44 if kind=='gru' else 32 if task=='care' else 48
   model=Model(kind,task,width)
   x=torch.randint(256,(2,79)) if task=='language' else torch.randn(2,79,5)
   full=model(x); state=None; out=[]
   for t in range(79):
    y,state=model.step(x[:,t],state); out.append(y)
   error=float((full-torch.stack(out,1)).abs().max()); assert error<2e-5
   changed=x.clone()
   if task=='language': changed[:,51:]=torch.randint(256,(2,28))
   else: changed[:,51:]=torch.randn(2,28,5)
   causal=float((full[:,:51]-model(changed)[:,:51]).abs().max()); assert causal<1e-6
   results.append(dict(task=task,kind=kind,stream_error=error,causal_error=causal,state_scalars_per_example=sum(h.numel()//2 for h in state['hidden'])))
print(json.dumps(results,indent=2)); (pathlib.Path(__file__).resolve().parents[1]/'results/stream_verification.json').write_text(json.dumps(results,indent=2))
