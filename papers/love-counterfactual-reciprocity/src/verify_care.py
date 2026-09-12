"""Check filtering against a distinct full 16-state inference implementation."""
import itertools,json,pathlib
import torch
from care import episodes,bayes,policy_metrics
from model import reflection_coefficients,affine_scan,serial_scan
torch.set_num_threads(1); torch.manual_seed(129)
data=episodes(115,3,13)
data['x']=data['x'].double(); h=.04; e=.1
states=torch.tensor(list(itertools.product([0.,1.],repeat=4)),dtype=torch.float64)
same=states[:,None,:]==states[None,:,:]
transition=(same.double()*(1-h)+h/2).prod(-1)
assert torch.allclose(transition.sum(-1),torch.ones(16,dtype=torch.float64))
distribution=torch.full((3,16),1/16,dtype=torch.float64); exact=[]
for t in range(13):
 if t: distribution=distribution@transition
 a=data['x'][:,t,:4].argmax(-1); observed=data['x'][:,t,4]>0
 implied=states[:,a].T.bool()
 likelihood=(implied==observed[:,None]).double()*(1-2*e)+e
 distribution=distribution*likelihood; distribution=distribution/distribution.sum(-1,keepdim=True)
 exact.append((distribution@transition)@states)
err=(torch.stack(exact,1)-bayes(data)).abs().max().item()
assert err<1e-12
v=torch.randn(2,19,3,2,dtype=torch.float64).tanh(); retain=torch.rand_like(v); raw=torch.randn_like(v)
a,b=reflection_coefficients(v,retain,raw); serr=(affine_scan(a,b)-serial_scan(a,b)).abs().max().item(); assert serr<1e-12
norm=float(torch.linalg.matrix_norm(a,ord=2).max()); assert norm<=float(retain.max())+1e-12
inputs=tuple(z[:1,:5,:1].clone().requires_grad_() for z in [v,retain,raw])
assert torch.autograd.gradcheck(lambda v,r,z: affine_scan(*reflection_coefficients(v,r,z)),inputs,fast_mode=True)
toy=episodes(151,16,8); oracle=policy_metrics(toy['truth'],toy); abstain=policy_metrics(torch.full_like(toy['truth'],.5),toy)
assert oracle['regret']==0 and oracle['harmful_rate']==0 and abstain['utility']==0
toy['permission'].zero_(); forbidden=policy_metrics(torch.ones_like(toy['truth']),toy); assert forbidden['help_rate']==0
result=dict(bayes_vs_enumeration_error=err,reflection_scan_error=serr,reflection_max_operator_norm=norm,oracle_checks=True,permission_checks=True)
print(json.dumps(result,indent=2))
(pathlib.Path(__file__).resolve().parents[1]/'results/care_verification.json').write_text(json.dumps(result,indent=2))
