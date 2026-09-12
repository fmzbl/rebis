"""Run a trained interactive care controller in a fresh synthetic episode."""
import argparse
import json
import pathlib
import torch
from evidence import EvidenceModel
from closed_loop import world,simulate

ROOT=pathlib.Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--kind',choices=['evidence','evidence_sum','evidence_gru'],default='evidence')
parser.add_argument('--seed',type=int,default=0)
parser.add_argument('--depth',type=int,choices=[2,3],default=3)
args=parser.parse_args()
torch.set_num_threads(1)
path=ROOT/'checkpoints'/f'closed_{args.kind}_s{args.seed}_n1200.pt'
saved=torch.load(path,weights_only=False)
model=EvidenceModel(**saved['config']);model.load_state_dict(saved['model']);model.eval()
result=simulate(world(7200001,1,16),'coherent',model,neural_depth=args.depth,keep_trace=True)
trace=[]
for entry in result.pop('trace'):
    code=entry['decision'][0]
    trace.append(dict(step=entry['step'],decision='wait' if code==0 else ('query' if code<=4 else 'assist'),
                      action=None if code==0 else (code-1)%4,
                      report=None if entry['report'][0]<0 else int(entry['report'][0]),
                      belief=[round(p,5) for p in entry['belief'][0]],
                      helper_cost=round(entry['helper_cost'][0],5)))
print(json.dumps(dict(checkpoint=str(path),depth=args.depth,trace=trace,
                      per_decision_metrics={k:float(v[0]) for k,v in result.items()},
                      note='Synthetic episode. Permission is supplied; beliefs are not a guarantee of human welfare.'),indent=2))
