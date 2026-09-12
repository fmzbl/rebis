"""Same target bytes at three context lengths; no checkpoint selection."""
import argparse, hashlib, json, math, pathlib
import torch
from torch.nn import functional as F
from model import Model
from train import bytes_data

ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=["protected","unprotected","reflection","gru"]

def wrapped_forward(model, x):
    """Inference-only position control; all learned parameters are unchanged."""
    y=model.input(x); length=y.shape[1]; width=y.shape[2]
    positions=(torch.arange(length,device=y.device)%128)[:,None]
    frequencies=torch.exp(torch.arange(0,width,2,device=y.device)*(-math.log(10000.)/width))
    pe=torch.stack(((positions*frequencies).sin(),(positions*frequencies).cos()),-1).reshape(length,width)
    y=y+.1*pe
    for block in model.blocks: y=block(y)
    return model.output(model.norm(y))


@torch.no_grad()
def score(model, data, length, wrapped=False):
    starts=torch.linspace(384,len(data)-129,512).long()
    total=0.
    for target_start in starts.split(12):
        ix=target_start[:,None]-(length-128)+torch.arange(length)[None,:]
        logits=(wrapped_forward(model,data[ix]) if wrapped else model(data[ix]))[:,-128:]
        targets=data[target_start[:,None]+torch.arange(1,129)[None,:]]
        total+=F.cross_entropy(logits.flatten(0,1),targets.flatten(),reduction="sum").item()
    return total/(512*128)/math.log(2)


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--available",action="store_true")
    parser.add_argument("--wrapped",action="store_true")
    args=parser.parse_args(); torch.set_num_threads(1); data=bytes_data("test")
    for kind in KINDS:
        width=48 if kind=="reflection" else 44
        for seed in range(3):
            tag=f"language_{kind}_w{width}_s{seed}_n1800"
            path=ROOT/"results"/(tag+".json")
            if not path.exists() and args.available: continue
            run=json.loads(path.read_text())
            checkpoint=ROOT/"checkpoints"/(tag+".pt")
            digest=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            assert digest==run["checkpoint_sha256"]
            target=ROOT/"results"/(("context_wrapped_" if args.wrapped else "context_")+tag+".json")
            if target.exists():
                assert json.loads(target.read_text())["checkpoint_sha256"]==digest
                continue
            saved=torch.load(checkpoint,weights_only=False)
            model=Model(**saved["config"]); model.load_state_dict(saved["model"]); model.eval()
            if args.wrapped:
                with torch.no_grad():
                    sample=data[:256].reshape(2,128)
                    assert torch.equal(wrapped_forward(model,sample),model(sample))
            rows=[dict(context=length,bpb=score(model,data,length,args.wrapped),target_bytes=65536)
                  for length in [128,256,512]]
            target.write_text(json.dumps(dict(kind=kind,seed=seed,checkpoint_sha256=digest,
                position_mode="wrapped_128" if args.wrapped else "global",rows=rows),indent=2))
            print(kind,seed,rows,flush=True)


if __name__=="__main__": main()
