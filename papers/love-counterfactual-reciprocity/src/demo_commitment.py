"""Run the selected byte model and the separate typed-record care example."""
import argparse,json,pathlib
import torch
from commitment import CommitmentModel
from commitment_geometry import demo
ROOT=pathlib.Path(__file__).resolve().parents[1]


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--kind',default='full',choices=['full','diagonal','scalar','gru','transformer'])
    parser.add_argument('--seed',type=int,default=0);parser.add_argument('--prompt',default='The ')
    parser.add_argument('--bytes',type=int,default=192);args=parser.parse_args()
    torch.set_num_threads(1)
    saved=torch.load(ROOT/'checkpoints'/f'commitment_{args.kind}_s{args.seed}_n1800.pt',weights_only=False)
    model=CommitmentModel(**saved['config']);model.load_state_dict(saved['model']);model.eval()
    initial=args.prompt.encode('utf-8')
    if not initial:raise ValueError('Supply a nonempty prompt')
    state=None;generated=bytearray(initial);gen=torch.Generator().manual_seed(840001)
    with torch.no_grad():
        for b in initial:logits,state=model.step(torch.tensor([b]),state)
        for _ in range(args.bytes):
            nxt=torch.multinomial((logits[0]/.8).softmax(-1),1,generator=gen)
            generated.append(int(nxt));logits,state=model.step(nxt,state)
    result=dict(kind=args.kind,seed=args.seed,prompt=args.prompt,generated_hex=generated.hex(),
                decoded=generated.decode('utf-8',errors='replace'),temperature=.8,sampling_seed=840001)
    (ROOT/'results/demo_commitment_language.json').write_text(json.dumps(result,indent=2))
    demo()
    print(json.dumps(result,indent=2))
