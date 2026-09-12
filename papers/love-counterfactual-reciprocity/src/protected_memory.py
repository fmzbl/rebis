"""Metric-weighted proximal matrix memory, with a paired unprotected control."""
import torch
from torch import nn
from torch.nn import functional as F


def write_coefficients(k, v, previous_query, retention, strength, protection):
    """Return left-affine maps for transposed (key x value) memory."""
    pk = k - protection[..., None] * previous_query * (previous_query*k).sum(-1, keepdim=True)
    address = strength[..., None] * pk / (1 + strength*(k*pk).sum(-1))[..., None]
    identity = torch.eye(k.shape[-1], dtype=k.dtype, device=k.device)
    a = retention[..., None, None] * (identity-address.unsqueeze(-1)*k.unsqueeze(-2))
    b = address.unsqueeze(-1)*v.unsqueeze(-2)
    return a, b


def matrix_scan(a, b, initial=None):
    """Inclusive reference scan: O(T log T) work, not a fused GPU kernel."""
    stride = 1
    while stride < b.shape[1]:
        a, b = (
            torch.cat((a[:, :stride], a[:, stride:]@a[:, :-stride]), 1),
            torch.cat((b[:, :stride], a[:, stride:]@b[:, :-stride]+b[:, stride:]), 1),
        )
        stride *= 2
    return b if initial is None else a@initial[:, None]+b


class ProtectedMemory(nn.Module):
    def __init__(self, kind, width):
        super().__init__()
        assert kind in ["protected", "unprotected"] and width % 2 == 0
        self.kind, self.width, self.heads = kind, width, width//2
        self.disable_protection = False
        self.project = nn.Linear(width, 4*width+3*self.heads)
        self.out = nn.Linear(width, width, bias=False)
        with torch.no_grad():
            self.project.bias[4*width:4*width+self.heads].fill_(4.)
            self.project.bias[4*width+self.heads:].zero_()

    def features(self, x):
        projected = self.project(x)
        q, k, v, gate = projected[..., :4*self.width].chunk(4, -1)
        shape = (*x.shape[:-1], self.heads, 2)
        q = F.normalize(q.reshape(shape), dim=-1, eps=1e-6)
        k = F.normalize(k.reshape(shape), dim=-1, eps=1e-6)
        v = v.tanh().reshape(shape)
        retention, strength, protection = projected[..., 4*self.width:].chunk(3, -1)
        protection = .95*protection.sigmoid()
        if self.kind == "unprotected" or self.disable_protection:
            protection = protection*0
        return q, k, v, gate.sigmoid(), retention.sigmoid(), F.softplus(strength), protection

    def forward(self, x):
        q, k, v, gate, retention, strength, protection = self.features(x)
        previous = torch.cat((torch.zeros_like(q[:, :1]), q[:, :-1]), 1)
        a, b = write_coefficients(k, v, previous, retention, strength, protection)
        state = matrix_scan(a, b)
        y = (state.transpose(-1, -2)@q.unsqueeze(-1)).squeeze(-1).reshape_as(x)
        return self.out(y*gate)

    def step(self, x, previous=None):
        q, k, v, gate, retention, strength, protection = self.features(x)
        old_query = torch.zeros_like(q) if previous is None else previous[1]
        a, b = write_coefficients(k, v, old_query, retention, strength, protection)
        state = b if previous is None else a@previous[0]+b
        y = (state.transpose(-1, -2)@q.unsqueeze(-1)).squeeze(-1).reshape_as(x)
        return self.out(y*gate), (state, q)
