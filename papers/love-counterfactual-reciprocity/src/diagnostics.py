"""Declared policy and coupling diagnostics on fixed seed-zero care models."""
import json,pathlib
import torch
from model import Model
from care import episodes,bayes,policy_metrics
ROOT=pathlib.Path(__file__).resolve().parents[1]
@torch.no_grad()
def main():
 torch.set_num_threads(1); curves=[]; gates=[]
 for kind in ['exchange','independent','reflection','gru','transformer']:
  width=28 if kind=='gru' else 32
  ck=ROOT/'checkpoints'/f'care_{kind}_w{width}_s0_n1200.pt'
  state=torch.load(ck,weights_only=False); model=Model(**state['config']); model.load_state_dict(state['model']); model.eval()
  collected=[]
  handles=[]
  if kind in ['exchange','reflection']:
   def hook(module,inputs,output):
    retained=output[...,width:2*width].sigmoid()
    raw=output[...,2*width:].reshape(*output.shape[:-1],width//2,2)
    collected.append(dict(retention=retained.mean().item(),coupling=raw[...,0].sigmoid().mean().item(),gate_above_half=(raw[...,0].sigmoid()>.5).float().mean().item()))
   handles=[b.mix.project.register_forward_hook(hook) for b in model.blocks]
  for seed in range(8):
   data=episodes(800000+seed,64,64); p=model(data['x']).sigmoid()
   for weight in [0.,.25,.5,1.,2.,4.,10.]:
    curves.append(dict(model=kind,seed=seed,self_weight=weight,min_probability=0.,**policy_metrics(p,data,weight)))
   for threshold in [.9,.95,.99]:
    curves.append(dict(model=kind,seed=seed,self_weight=.5,min_probability=threshold,**policy_metrics(p,data,.5,threshold)))
  for handle in handles: handle.remove()
  if collected: gates.append(dict(model=kind,**{key:sum(r[key] for r in collected)/len(collected) for key in collected[0]}))
 for seed in range(8):
  data=episodes(800000+seed,64,64); p=bayes(data)
  for weight in [0.,.25,.5,1.,2.,4.,10.]:
   curves.append(dict(model='bayes_fixed',seed=seed,self_weight=weight,min_probability=0.,**policy_metrics(p,data,weight)))
  for threshold in [.9,.95,.99]:
   curves.append(dict(model='bayes_fixed',seed=seed,self_weight=.5,min_probability=threshold,**policy_metrics(p,data,.5,threshold)))
 result=dict(curves=curves,gates=gates,scope='Fixed seed-zero checkpoints only; diagnostic grid, no policy selection.')
 (ROOT/'results/diagnostics.json').write_text(json.dumps(result,indent=2)); print(gates)
if __name__=='__main__': main()
