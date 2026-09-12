"""Use saved recurrent models with an actual constant-state per-step interface."""
import argparse,pathlib
import torch
from model import Model
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(task,kind):
 compact=kind in ['gru','protected','unprotected']
 width=44 if task=='language' and compact else 28 if compact else 48 if task=='language' else 32
 steps=1800 if task=='language' else 1200
 path=ROOT/'checkpoints'/f'{task}_{kind}_w{width}_s0_n{steps}.pt'
 saved=torch.load(path,weights_only=False); model=Model(**saved['config']); model.load_state_dict(saved['model']); model.eval()
 return model
@torch.no_grad()
def main():
 p=argparse.ArgumentParser(); p.add_argument('--task',choices=['language','care'],default='care')
 p.add_argument('--kind',choices=['exchange','independent','reflection','gru','protected','unprotected'],default='exchange')
 p.add_argument('--prompt',default='The '); p.add_argument('--bytes',type=int,default=240); args=p.parse_args()
 torch.set_num_threads(1); torch.manual_seed(117); model=load(args.task,args.kind); state=None
 if args.task=='language':
  if not args.prompt: p.error('A nonempty prompt is required')
  output=list(args.prompt.encode())
  for value in output: logits,state=model.step(torch.tensor([value]),state)
  for _ in range(args.bytes):
   value=int(torch.multinomial((logits[0]/.8).softmax(-1),1)); output.append(value)
   logits,state=model.step(torch.tensor([value]),state)
  print(bytes(output).decode('utf-8',errors='replace'))
 else:
  # Illustrative repeated outcomes for four actions; not a real person's data.
  history=[(0,1),(1,0),(2,1),(3,0)]*6
  for action,report in history:
   x=torch.zeros(1,5); x[0,action]=1; x[0,4]=2*report-1
   logits,state=model.step(x,state)
  probability=logits.sigmoid()[0]; costs=torch.tensor([.4,.1,.2,.3]); permission=torch.tensor([True,True,False,True])
  score=(2*probability-1-.5*costs).masked_fill(~permission,-torch.inf)
  choice=int(score.argmax()) if score.max()>0 else None
  print('Estimated probability of benefit:',probability.tolist())
  print('Costs:',costs.tolist(),'permission:',permission.tolist())
  print('Selected action (None means abstain):',choice)
if __name__=='__main__': main()
