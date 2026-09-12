"""Numerical invariants that matter for causal training and exact evidence expiry."""
import json, pathlib, time
import torch
from model import LanguageModel, ridge_read, ridge_read_sequential
torch.set_num_threads(1); torch.manual_seed(777); results={}
q,k,v=[torch.randn(2,11,2,4,dtype=torch.float64) for _ in range(3)]
w=torch.rand(2,11,2,dtype=torch.float64); lam=torch.ones(2,dtype=torch.float64)*.3
for window in [0,4]:
    a=ridge_read(q,k,v,w,lam,window); b=ridge_read_sequential(q,k,v,w,lam,window)
    err=(a-b).abs().max().item(); assert err<1e-10; results[f'sequential_error_window_{window}']=err
    inputs=tuple(z.clone().requires_grad_() for z in [q[:1,:5],k[:1,:5],v[:1,:5],w[:1,:5],lam])
    assert torch.autograd.gradcheck(lambda *z: ridge_read(*z,window),inputs,fast_mode=True)
for kind in ['ridge','ridge_window','delta','gru','transformer']:
    width={'gru':44,'transformer':52}.get(kind,48)
    m=LanguageModel(kind,width=width); x=torch.randint(0,256,(2,64)); z=x.clone(); z[:,41:]=torch.randint(0,256,(2,23))
    err=(m(x)[:,:41]-m(z)[:,:41]).abs().max().item(); assert err<1e-6
    tick=time.perf_counter(); m(torch.randint(0,256,(8,96))).square().mean().backward()
    results[kind]=dict(causality_error=err,forward_backward_seconds=time.perf_counter()-tick,parameters=sum(p.numel() for p in m.parameters()))
print(json.dumps(results,indent=2))
(pathlib.Path(__file__).resolve().parents[1]/'results/model_checks.json').write_text(json.dumps(results,indent=2))
