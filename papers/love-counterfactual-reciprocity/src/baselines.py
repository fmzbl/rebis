"""Exact filtering controls using the same observations, costs, and permissions."""
import json,pathlib
import torch
from care import episodes,bayes,policy_metrics
ROOT=pathlib.Path(__file__).resolve().parents[1]
if __name__=='__main__':
 torch.set_num_threads(1); rows=[]
 conditions=[('standard',64,.04,.1),('long',256,.04,.1),('fast_change',64,.15,.1),('noisy',64,.04,.3),('stable',64,0.,.1)]
 for name,length,hazard,noise in conditions:
  for seed in range(8):
   data=episodes(800000+seed,64,length,hazard,noise)
   predictions=dict(bayes_fixed=bayes(data),bayes_matched=bayes(data,hazard,noise),
                    abstain=torch.full_like(data['truth'],.5),always_help=torch.ones_like(data['truth']),oracle=data['truth'])
   for model,p in predictions.items(): rows.append(dict(model=model,condition=name,seed=seed,**policy_metrics(p,data)))
 (ROOT/'results/baselines.json').write_text(json.dumps(rows,indent=2))
 for model in predictions:
  g=[r for r in rows if r['model']==model and r['condition']=='standard']
  print(model,{k:sum(r[k] for r in g)/len(g) for k in ['benefit','self_cost','utility','harmful_rate','help_rate']})
