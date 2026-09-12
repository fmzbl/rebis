"""Numerical obligations for the independent normalized-evidence mechanism."""
import json
import pathlib
import torch
from evidence import EvidenceModel, scan

ROOT = pathlib.Path(__file__).resolve().parents[1]
torch.set_num_threads(1)
torch.manual_seed(1729)
a = torch.rand(2, 17, 5, dtype=torch.float64)*.8+.1
w = torch.rand_like(a)+.05
v = torch.rand_like(a)*2-1
n, d = torch.zeros_like(a[:, 0]), torch.ones_like(a[:, 0])
serial_n, serial_d = [], []
for t in range(a.shape[1]):
    n, d = a[:, t]*n+w[:, t]*v[:, t], a[:, t]*d+w[:, t]
    serial_n.append(n); serial_d.append(d)
ns, ds = torch.stack(serial_n, 1), torch.stack(serial_d, 1)
np, dp = scan(a, w*v), scan(a, w, torch.ones_like(d))
scan_error = max((ns-np).abs().max().item(), (ds-dp).abs().max().item())
assert scan_error < 1e-12 and (np/dp).abs().max() <= 1

# For fixed future retention/value features, d read_T / d write_weight_j.
weights = w.clone().requires_grad_()
read = scan(a, weights*v)/scan(a, weights, torch.ones_like(d))
g = torch.autograd.grad(read[:, -1].sum(), weights)[0]
survival = torch.ones_like(w)
for j in range(w.shape[1]-2, -1, -1):
    survival[:, j] = survival[:, j+1]*a[:, j+1]
analytic = survival*(v-read[:, -1, None])/dp[:, -1, None]
influence_error = (g-analytic).abs().max().item()
assert influence_error < 1e-12
gradcheck = torch.autograd.gradcheck(lambda aa, ww, vv: scan(aa, ww*vv)/scan(aa, ww, torch.ones_like(d)),
                                   (a[:, :3].requires_grad_(), w[:, :3].requires_grad_(), v[:, :3].requires_grad_()))
rows = []
for task in ['care', 'language']:
    for kind in ['evidence', 'evidence_sum', 'evidence_gru']:
        width = (44 if task == 'language' else 28) if kind == 'evidence_gru' else (48 if task == 'language' else 32)
        model = EvidenceModel(kind, task, width).double().eval()
        x = torch.randint(256, (2, 17)) if task == 'language' else torch.randn(2, 17, 5, dtype=torch.float64)
        with torch.no_grad():
            full = model(x)
            state, streamed = None, []
            for t in range(17):
                out, state = model.step(x[:, t], state)
                streamed.append(out)
            error = (torch.stack(streamed, 1)-full).abs().max().item()
            xx = x.clone()
            xx[:, 9:] = (xx[:, 9:]+1)%256 if task == 'language' else xx[:, 9:]+10
            causal_error = (model(xx)[:, :9]-full[:, :9]).abs().max().item()
        assert error < 1e-11 and causal_error == 0
        rows.append(dict(task=task, kind=kind, parameters=model.parameters_used(),
                         streaming_error=error, causal_error=causal_error))

# Exact enumeration of randomized observation action and noisy report.
ips = []
for truth in [0, 1]:
    expected = 0.
    for observation_action in range(4):
        for report in [0, 1]:
            chance = .9 if report == truth else .1
            expected += .25*chance*4*(observation_action == 2)*((1-report)-.1)/.8
    assert abs(expected-(1-truth)) < 1e-12
    ips.append(dict(truth=truth, expected_estimated_harm=expected))
result = dict(scan_error=scan_error, influence_error=influence_error,
              convex_hull_max=abs(np/dp).max().item(), gradcheck=gradcheck,
              models=rows, observable_harm_enumeration=ips)
(ROOT/'results/evidence_verification.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
