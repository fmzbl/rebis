"""Sample a trained model by recomputing a bounded context (no optimized KV cache)."""
import argparse, pathlib
import torch
from model import LanguageModel
ROOT=pathlib.Path(__file__).resolve().parents[1]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--kind',default='ridge_window',choices=['ridge','ridge_window','delta','gru','transformer'])
    p.add_argument('--checkpoint'); p.add_argument('--prompt',default='JULIET:\n')
    p.add_argument('--bytes',type=int,default=300); p.add_argument('--temperature',type=float,default=.8)
    p.add_argument('--seed',type=int,default=11); args=p.parse_args()
    if args.temperature<=0 or args.bytes<0 or not args.prompt: p.error('Need positive temperature, nonnegative bytes, and a nonempty prompt')
    torch.set_num_threads(1); torch.manual_seed(args.seed)
    widths=dict(ridge=48,ridge_window=48,delta=48,gru=44,transformer=52)
    path=pathlib.Path(args.checkpoint) if args.checkpoint else ROOT/'checkpoints'/f'{args.kind}_w{widths[args.kind]}_win24_s0_n1200_lr0.002.pt'
    saved=torch.load(path,weights_only=False); model=LanguageModel(**saved['config']); model.load_state_dict(saved['model']); model.eval()
    tokens=list(args.prompt.encode('utf-8'))
    with torch.no_grad():
        for _ in range(args.bytes):
            logits=model(torch.tensor([tokens[-saved['args']['context']:]],dtype=torch.long))[0,-1]
            tokens.append(int(torch.multinomial((logits/args.temperature).softmax(-1),1).item()))
    print(bytes(tokens).decode('utf-8',errors='replace'))
