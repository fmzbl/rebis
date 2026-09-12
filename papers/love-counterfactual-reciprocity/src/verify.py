"""Substantive numerical contracts for the proposed recurrence."""
import json,pathlib
import torch
from model import Model,affine_scan,serial_scan,exchange_coefficients
torch.set_num_threads(1); torch.manual_seed(171); results={}
v=torch.randn(2,19,3,2,dtype=torch.float64).tanh()
r=torch.rand_like(v); c=torch.rand_like(v)
a,b=exchange_coefficients(v,r,c); init=torch.randn_like(b[:,0]).tanh()
err=(affine_scan(a,b,init)-serial_scan(a,b,init)).abs().max().item(); assert err<1e-12
results['scan_error']=err; results['state_bound']=float(affine_scan(a,b,init).abs().max())
assert results['state_bound']<=1
inputs=tuple(z[:1,:5,:1].clone().requires_grad_() for z in [v,r,c])
assert torch.autograd.gradcheck(lambda v,r,c: affine_scan(*exchange_coefficients(v,r,c)),inputs,fast_mode=True)
# Check the local solve independently, with arbitrary proposals.
proposal=torch.randn(11,2,dtype=torch.float64); coupling=torch.rand_like(proposal)
k,e=coupling.unbind(-1)
lhs=torch.stack((1+k,-k,-e,1+e),-1).reshape(11,2,2)
_,sol=exchange_coefficients(proposal,torch.zeros_like(proposal),coupling)
local_err=(sol-torch.linalg.solve(lhs,proposal.unsqueeze(-1)).squeeze(-1)).abs().max().item()
assert local_err<1e-12; results['local_solve_error']=local_err
for kind,width in [('exchange',48),('independent',48),('gru',44),('transformer',48)]:
 m=Model(kind,'language',width=width); x=torch.randint(256,(2,64)); y=x.clone(); y[:,39:]=torch.randint(256,(2,25))
 error=(m(x)[:,:39]-m(y)[:,:39]).abs().max().item(); assert error<1e-6
 results[kind]=dict(causal_error=error,allocated_parameters=sum(p.numel() for p in m.parameters()),used_parameters=m.parameters_used())
print(json.dumps(results,indent=2))
(pathlib.Path(__file__).resolve().parents[1]/'results/verification.json').write_text(json.dumps(results,indent=2))
