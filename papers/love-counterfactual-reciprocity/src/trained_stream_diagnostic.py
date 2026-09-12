"""Separate roundoff from algorithmic disagreement on a trained long input."""
import json, math, pathlib
import torch
from torch.nn import functional as F
from stream import load
from train import bytes_data

ROOT=pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1)
    data=bytes_data("test"); x=data[:512][None]; target=data[1:513]
    records=[]
    for precision in ["float32","float64"]:
        model=load("language","protected")
        if precision=="float64": model=model.double()
        with torch.no_grad():
            full=model(x); state=None; values=[]
            for t in range(512):
                out,state=model.step(x[:,t],state); values.append(out)
            streamed=torch.stack(values,1)
            error=(full-streamed).abs().max().item()
            full_bpb=F.cross_entropy(full[0],target).item()/math.log(2)
            stream_bpb=F.cross_entropy(streamed[0],target).item()/math.log(2)
        records.append(dict(precision=precision,max_logit_error=error,
                            max_abs_logit=full.abs().max().item(),
                            full_bpb=full_bpb,stream_bpb=stream_bpb,
                            bpb_difference=stream_bpb-full_bpb))
    result=dict(initial_float32_absolute_threshold=2e-5,
                initial_threshold_exceeded=records[0]["max_logit_error"]>2e-5,rows=records)
    (ROOT/"results/protection_trained_stream.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    # Score discrepancy must be below the 0.001 BPB reporting precision.
    # Double precision independently checks whether reassociation explains it.
    assert abs(records[0]["bpb_difference"])<1e-4
    assert records[1]["max_logit_error"]<1e-10


if __name__=="__main__": main()
