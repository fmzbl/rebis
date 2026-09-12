"""Independent numerical checks for the protected-memory continuation."""
import json, pathlib
import torch
from torch.nn import functional as F
from protected_memory import write_coefficients, matrix_scan, ProtectedMemory
from model import Model
ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(1); torch.manual_seed(20260908)
    dtype = torch.float64
    k = F.normalize(torch.randn(11, 2, dtype=dtype), dim=-1)
    r = F.normalize(torch.randn(11, 2, dtype=dtype), dim=-1)
    v = torch.randn(11, 2, dtype=dtype)
    alpha = torch.rand(11, dtype=dtype)
    strength = .1+torch.rand(11, dtype=dtype)*3
    gamma = torch.rand(11, dtype=dtype)*.95
    old = torch.randn(11, 2, 2, dtype=dtype)
    a, b = write_coefficients(k, v, r, alpha, strength, gamma)
    new = a@old+b
    p = torch.eye(2, dtype=dtype)-gamma[:, None, None]*r[:, :, None]*r[:, None, :]
    invp = torch.linalg.inv(p)
    decayed = alpha[:, None, None]*old
    direct = torch.linalg.solve(
        invp+strength[:, None, None]*k[:, :, None]*k[:, None, :],
        invp@decayed+strength[:, None, None]*k[:, :, None]*v[:, None, :])
    solve_error = (new-direct).abs().max().item()
    assert solve_error < 1e-12
    actual_interference = ((new-decayed).transpose(-1, -2)@r[..., None]).squeeze(-1)
    residual = v-(decayed.transpose(-1, -2)@k[..., None]).squeeze(-1)
    dot = (r*k).sum(-1)
    factor = strength*(1-gamma)*dot/(1+strength*(1-gamma*dot.square()))
    formula_error = (actual_interference-factor[:, None]*residual).abs().max().item()
    assert formula_error < 1e-12
    aa, bb = write_coefficients(k, v, r, alpha, strength, torch.zeros_like(gamma))
    unprotected = aa@old+bb
    plain_interference = ((unprotected-decayed).transpose(-1, -2)@r[..., None]).squeeze(-1).norm(dim=-1)
    assert (actual_interference.norm(dim=-1) <= plain_interference+1e-12).all()
    aa, bb = write_coefficients(k, v, r, alpha, strength, torch.ones_like(gamma))
    exact = ((aa@old+bb-decayed).transpose(-1, -2)@r[..., None]).abs().max().item()
    assert exact < 1e-12
    aa = a.reshape(1, 11, 1, 2, 2)
    bb = b.reshape(1, 11, 1, 2, 2)
    initial = old[:1, None]
    state = initial; serial = []
    for t in range(11):
        state = aa[:, t]@state+bb[:, t]; serial.append(state)
    scan_error = (matrix_scan(aa, bb, initial)-torch.stack(serial, 1)).abs().max().item()
    assert scan_error < 1e-12
    small = ProtectedMemory("protected", 4).double()
    x = torch.randn(1, 4, 4, dtype=dtype, requires_grad=True)
    assert torch.autograd.gradcheck(small, (x,), fast_mode=True)
    rows = []
    for task, width in [("language", 44), ("care", 28)]:
        for kind in ["protected", "unprotected"]:
            model = Model(kind, task, width).eval()
            x = torch.randint(256, (2, 39)) if task == "language" else torch.randn(2, 39, 5)
            with torch.no_grad():
                full = model(x); state = None; streamed = []
                for t in range(x.shape[1]):
                    y, state = model.step(x[:, t], state); streamed.append(y)
                error = (full-torch.stack(streamed, 1)).abs().max().item()
                changed = x.clone()
                changed[:, 20:] = torch.randint(256, changed[:, 20:].shape) if task == "language" else torch.randn_like(changed[:, 20:])
                causal = (full[:, :20]-model(changed)[:, :20]).abs().max().item()
            assert error < 2e-5 and causal < 1e-6
            rows.append(dict(task=task, kind=kind, streaming_error=error, causal_error=causal,
                             parameters=sum(p.numel() for p in model.parameters()), effective_parameters=model.parameters_used(),
                             state_scalars=sum(s.numel()+q.numel() for s, q in state["hidden"])//2))
    result = dict(proximal_solve_error=solve_error, interference_identity_error=formula_error,
                  exact_protection_error=exact, scan_error=scan_error, gradcheck=True, models=rows)
    (ROOT/"results/protection_verification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
