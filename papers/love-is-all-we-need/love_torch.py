"""Causal, differentiable prototype of a LOVE language-model block.

Reference only: Python loops, externally supplied admission markers, no fused
kernel, no automatic revocation. NumPy's general QP is not used here. Float64
is recommended for inspecting certificates. Hard projection uses detached SVD.
"""
import torch
from torch import nn
from torch.nn import functional as F


class LOVEBlock(nn.Module):
    def __init__(self, width=32, memory_dim=16, capacity=4, budget=0.0, ridge=0.05):
        super().__init__()
        if width <= 0 or memory_dim <= 0 or capacity < 0 or budget < 0 or ridge <= 0:
            raise ValueError("invalid LOVE configuration")
        self.dim, self.capacity, self.budget, self.ridge = memory_dim, capacity, budget, ridge
        self.norm = nn.LayerNorm(width)
        self.qkv = nn.Linear(width, 3 * memory_dim, bias=False)
        self.write_gate = nn.Linear(width, 1)
        self.output = nn.Linear(memory_dim, width, bias=False)
        self.ff_norm = nn.LayerNorm(width)
        self.ff = nn.Sequential(nn.Linear(width, 2 * width), nn.GELU(), nn.Linear(2 * width, width))

    def forward(self, x, commit_mask=None, return_diagnostics=False):
        batch, length, _ = x.shape
        if commit_mask is None:
            commit_mask = torch.zeros((batch, length), dtype=torch.bool, device=x.device)
        if commit_mask.shape != (batch, length):
            raise ValueError("commit_mask must have shape [batch, length]")
        h = self.norm(x)
        q, k, v = self.qkv(h).chunk(3, dim=-1)
        q, k = F.normalize(q, dim=-1), F.normalize(k, dim=-1)
        gates = self.write_gate(h).sigmoid()
        outputs, diagnostics = [], []
        eye = torch.eye(self.dim, dtype=x.dtype, device=x.device)
        for b in range(batch):
            memory = x.new_zeros((self.dim, self.dim))
            anchors, targets, remaining = [], [], []
            reads = []
            for t in range(length):
                # The association (x[t-1] -> x[t]) is available at position t.
                if t:
                    key, value = k[b, t - 1], v[b, t]
                    a = torch.stack(anchors, dim=1) if anchors else x.new_empty((self.dim, 0))
                    budgets = torch.stack(remaining) if remaining else x.new_empty(0)
                    hard = budgets.detach() <= 1e-10
                    if bool(hard.any()):
                        u, singular, _ = torch.linalg.svd(a[:, hard].detach(), full_matrices=False)
                        rank = int((singular > singular[0] * 1e-10).sum())
                        projector = eye - u[:, :rank] @ u[:, :rank].T
                    else:
                        projector = eye
                    pk = projector @ key
                    soft = projector @ a[:, ~hard]
                    weights = 1.0 / (budgets[~hard].square() + 0.01)
                    metric = self.ridge * eye + (soft * weights) @ soft.T
                    p = projector @ torch.linalg.solve(metric, pk)
                    direction = p / (1 + key @ p)
                    error = value - memory @ key
                    delta = gates[b, t, 0] * torch.outer(error, direction)
                    if anchors:
                        usage = torch.linalg.vector_norm(delta @ a, dim=0)
                        if bool((~hard).any()):
                            gamma = torch.clamp((budgets[~hard] / usage[~hard].clamp_min(1e-20)).min(), max=1.0)
                            delta = delta * gamma
                        usage = torch.linalg.vector_norm(delta @ a, dim=0)
                        remaining = list((budgets - usage).clamp_min(0).unbind())
                    memory = memory + delta
                    if bool(commit_mask[b, t]) and len(anchors) < self.capacity:
                        anchors.append(key.detach())
                        targets.append((memory @ key.detach()).detach())
                        remaining.append(x.new_tensor(self.budget))
                reads.append(memory @ q[b, t])
            outputs.append(torch.stack(reads))
            if return_diagnostics:
                drift = [torch.linalg.vector_norm(memory @ a - target).detach().item()
                         for a, target in zip(anchors, targets)]
                diagnostics.append({"drift": drift, "remaining": [z.detach().item() for z in remaining],
                                    "admitted": len(anchors)})
        y = x + self.output(torch.stack(outputs))
        y = y + self.ff(self.ff_norm(y))
        return (y, diagnostics) if return_diagnostics else y


class LOVELanguageModel(nn.Module):
    def __init__(self, vocabulary=32, width=32, memory_dim=16, layers=1,
                 capacity=4, budget=0.0):
        super().__init__()
        self.embedding = nn.Embedding(vocabulary, width)
        self.blocks = nn.ModuleList([LOVEBlock(width, memory_dim, capacity, budget) for _ in range(layers)])
        self.norm = nn.LayerNorm(width)
        self.head = nn.Linear(width, vocabulary, bias=False)

    def forward(self, tokens, commit_mask=None):
        x = self.embedding(tokens)
        for block in self.blocks:
            x = block(x, commit_mask)
        return self.head(self.norm(x))
