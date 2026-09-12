"""Reproduce the manuscript's small memory experiments, not an LM benchmark.

Run: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments.py
Requires numpy, scipy, matplotlib; --torch-check additionally requires torch.
"""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import null_space
from scipy.optimize import nnls
from scipy.stats import t as student_t
from love import LoveMemory, qp_write

ROOT = Path(__file__).resolve().parent


def mean_ci(values):
    a = np.asarray(values, dtype=float)
    half = student_t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a)) if len(a) > 1 else 0.0
    return {"mean": float(a.mean()), "ci95_half": float(half), "n": len(a)}


def unit_columns(x):
    return x / np.linalg.norm(x, axis=0, keepdims=True)


def problem(seed, d=32, v=16, m=8, n=16):
    rng = np.random.default_rng(seed)
    basis = np.linalg.qr(rng.normal(size=(d, d)))[0]
    anchors = basis[:, :m]
    keys = 0.8 * anchors @ unit_columns(rng.normal(size=(m, n))) + 0.6 * basis[:, m:m+n]
    old_values, new_values = unit_columns(rng.normal(size=(v, m))), unit_columns(rng.normal(size=(v, n)))
    initial = old_values @ anchors.T
    order = np.concatenate([rng.permutation(n) for _ in range(10)])
    return anchors, old_values, keys, new_values, initial, order


def error(read, keys, values):
    return float(np.mean(np.sum((read(keys) - values) ** 2, axis=0)))


def interference(seeds):
    rows = []
    ridge = 0.05
    for seed in seeds:
        a, y, k, v, initial, order = problem(seed)
        for name in ["frozen", "proximal_delta", "gated_delta_fixed_0.99", "anchor_replay", "projected_proximal_delta", "love_hard", "love_budget_0.10", "love_qp_budget_0.10", "clip_hard", "full_kv_softmax"]:
            w = initial.copy()
            memory = None
            if name.startswith("love") or name == "clip_hard":
                memory = LoveMemory(32, 16, capacity=8, matrix=initial, ridge=ridge,
                                    solver="qp" if "qp" in name else "clip" if name == "clip_hard" else "directional")
                for key in a.T:
                    memory.protect(key, 0.1 if "budget" in name else 0)
            p = np.eye(32) - a @ a.T
            start = time.perf_counter()
            for i in order:
                key, value = k[:, i], v[:, i]
                if memory:
                    memory.write(key, value)
                elif name == "projected_proximal_delta":
                    pk = p @ key
                    w += np.outer(value - w @ key, pk) / (ridge + key @ pk)
                elif name in {"proximal_delta", "gated_delta_fixed_0.99", "anchor_replay"}:
                    if name == "gated_delta_fixed_0.99":
                        w *= 0.99
                    w += np.outer(value - w @ key, key) / (ridge + key @ key)
                    if name == "anchor_replay":
                        for old_key, old_value in zip(a.T, y.T):
                            w += np.outer(old_value - w @ old_key, old_key) / (ridge + old_key @ old_key)
            if name == "full_kv_softmax":
                all_keys, all_values = np.column_stack([a, k[:, order]]), np.column_stack([y, v[:, order]])
                def read(q):
                    score = 32 * all_keys.T @ q
                    exp = np.exp(score - score.max(axis=0, keepdims=True))
                    return all_values @ (exp / exp.sum(axis=0, keepdims=True))
                floats = all_keys.size + all_values.size
            else:
                if memory:
                    w = memory.matrix
                read = lambda q: w @ q
                floats = w.size + (8 * (32 + 16 + 3) if memory else a.size + y.size if name in {"anchor_replay", "projected_proximal_delta"} else 0)
            certs = memory.certificates() if memory else []
            rows.append({"seed": seed, "method": name, "old_mse": error(read, a, y),
                         "new_mse": error(read, k, v), "state_floats": floats,
                         "elapsed_seconds": time.perf_counter() - start,
                         "max_certificate_excess": max([c["drift"] - c["budget"] for c in certs] + [0])})
    summary = {name: {metric: mean_ci([r[metric] for r in rows if r["method"] == name]) for metric in ["old_mse", "new_mse", "max_certificate_excess"]}
               for name in sorted({r["method"] for r in rows})}
    return {"config": {"key_dim": 32, "value_dim": 16, "anchors": 8, "new_pairs": 16,
                       "writes": 160, "correlation": 0.8, "ridge": ridge, "softmax_scale": 32},
            "rows": rows, "summary": summary}


def mediator_comparison(seeds):
    rows, kkt = [], []
    for seed in seeds:
        rng = np.random.default_rng(10000 + seed)
        d, v, m = 16, 8, 5
        a = unit_columns(rng.normal(size=(d, m)))
        w = rng.normal(size=(v, d)) / np.sqrt(d)
        key, value = unit_columns(rng.normal(size=(d, 1)))[:, 0], rng.normal(size=v)
        for budget in [0, 0.01, 0.05, 0.2, 1.0]:
            for method in ["qp", "directional", "clip"]:
                memory = LoveMemory(d, v, capacity=m, matrix=w, solver=method)
                for anchor in a.T:
                    memory.protect(anchor, budget)
                memory.write(key, value)
                delta = memory.matrix - w
                acquisition = np.linalg.norm(value - memory.read(key)) ** 2
                objective = 0.5 * acquisition + 0.025 * np.linalg.norm(delta) ** 2
                rows.append({"seed": seed, "budget": budget, "method": method,
                             "acquisition_error": float(acquisition), "objective": float(objective),
                             "max_drift": max(c["drift"] for c in memory.certificates())})
                if method == "qp" and budget > 0:
                    residual = value - w @ key
                    norm = np.linalg.norm(residual)
                    z = delta.T @ (residual / norm)
                    grad = key * (key @ z - norm) + 0.05 * z
                    costs = a.T @ z
                    active = np.abs(np.abs(costs) - budget) < 1e-6
                    normals = a[:, active] * np.sign(costs[active])
                    multipliers = nnls(normals, -grad)[0] if active.any() else np.empty(0)
                    kkt.append(float(np.linalg.norm(grad + normals @ multipliers)))
    return {"rows": rows, "max_kkt_stationarity_residual": max(kkt)}


def lifetime_and_revision():
    key, value = np.array([1., 0.]), np.array([1.])
    lifetime = LoveMemory(2, 1, capacity=1, matrix=np.array([[1., 0.]]), solver="qp")
    ident = lifetime.protect(key, 0.1)
    per_step = np.array([[1., 0.]])
    for _ in range(40):
        lifetime.write(key, -value)
        per_step += qp_write(per_step, key, -value, key[:, None], np.array([0.1]))
    hard = LoveMemory(2, 1, capacity=1, matrix=np.array([[1., 0.]]))
    marker = hard.protect(key)
    for _ in range(20):
        hard.write(key, -value)
    blocked_error = float(np.linalg.norm(hard.read(key) + value) ** 2)
    hard.revoke(marker)
    for _ in range(20):
        hard.write(key, -value)
    hard.protect(key)
    return {"lifetime": lifetime.certificates()[0], "per_step_drift": float(abs(per_step[0, 0] - 1)),
            "revision_error_before_revoke": blocked_error,
            "revision_error_after_revoke": float(np.linalg.norm(hard.read(key) + value) ** 2),
            "wrong_commitment": "If the old target is wrong, hard protection preserves the wrong target until revoked."}


def capacity(seeds):
    rows = []
    for seed in seeds:
        rng = np.random.default_rng(20000 + seed)
        q = np.linalg.qr(rng.normal(size=(32, 32)))[0]
        key = unit_columns(rng.normal(size=(32, 1)))[:, 0]
        value = unit_columns(rng.normal(size=(8, 1)))[:, 0]
        for rank in [0, 8, 16, 24, 32]:
            memory = LoveMemory(32, 8, capacity=32)
            for a in q[:, :rank].T:
                memory.protect(a)
            record = memory.write(key, value)
            rows.append({"seed": seed, "rank": rank, "error": record["after"], "write_norm": record["write_norm"]})
    return rows


def torch_check():
    import torch
    from love_torch import LOVELanguageModel
    torch.set_num_threads(1)
    torch.manual_seed(314159)
    model = LOVELanguageModel(vocabulary=24, width=24, memory_dim=12, capacity=3).double()
    tokens = torch.randint(24, (2, 16))
    flags = torch.zeros_like(tokens, dtype=torch.bool)
    flags[:, [1, 3, 5]] = True
    logits = model(tokens, flags)
    changed = tokens.clone()
    changed[:, 8:] = (changed[:, 8:] + 1) % 24
    prefix_difference = (logits[:, :8] - model(changed, flags)[:, :8]).abs().max().item()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
    losses = []
    for _ in range(40):
        optimizer.zero_grad()
        prediction = model(tokens, flags)
        loss = torch.nn.functional.cross_entropy(prediction[:, :-1].reshape(-1, 24), tokens[:, 1:].reshape(-1))
        loss.backward()
        if not all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters()):
            raise RuntimeError("nonfinite gradient")
        losses.append(loss.item())
        optimizer.step()
    _, diagnostics = model.blocks[0](model.embedding(tokens), flags, return_diagnostics=True)
    max_drift = max(d for item in diagnostics for d in item["drift"])
    assert prefix_difference < 1e-12
    assert max_drift < 1e-8
    assert losses[-1] < losses[0]
    return {"torch_version": torch.__version__, "seed": 314159,
            "parameters": sum(p.numel() for p in model.parameters()),
            "prefix_difference": prefix_difference, "max_hard_anchor_drift": max_drift,
            "steps": 40, "initial_training_loss": losses[0], "final_training_loss": losses[-1],
            "scope": "Optimization and causality check on one fixed batch; no held-out quality claim."}


def figures(result):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
    directory = ROOT / "figures"
    directory.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), constrained_layout=True)
    names = ["proximal_delta", "anchor_replay", "projected_proximal_delta", "love_hard", "love_budget_0.10", "full_kv_softmax"]
    labels = ["Delta", "Replay", "Projected", "LOVE hard", "LOVE 0.1", "KV softmax"]
    summary = result["interference"]["summary"]
    for ax, metric, title in zip(axes, ["old_mse", "new_mse"], ["Retained associations", "New associations"]):
        values = [max(summary[n][metric]["mean"], 1e-16) for n in names]
        ax.bar(np.arange(len(names)), values, color=["#777777", "#999999", "#8888aa", "#183e61", "#368b94", "#b79353"])
        ax.set_yscale("log")
        ax.set_ylim(1e-16, 10)
        ax.set_xticks(np.arange(len(names)), labels, rotation=30, ha="right")
        ax.set_ylabel("Mean squared vector error (log scale)")
        ax.set_title(title)
    fig.savefig(directory / "interference.pdf")
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), constrained_layout=True)
    for method, label in [("qp", "LOVE exact QP"), ("directional", "LOVE directional"), ("clip", "Clipped delta")]:
        budgets = [0, 0.01, 0.05, 0.2, 1.0]
        values = [np.mean([r["objective"] for r in result["mediator"]["rows"] if r["method"] == method and r["budget"] == b]) for b in budgets]
        axes[0].plot(budgets, values, "o-", label=label)
    axes[0].set_xlabel("Lifetime budget per association")
    axes[0].set_ylabel("Single-write regularized objective")
    axes[0].legend(fontsize=8)
    ranks = [0, 8, 16, 24, 32]
    values = [np.mean([r["error"] for r in result["capacity"] if r["rank"] == rank]) for rank in ranks]
    axes[1].plot(ranks, values, "o-", color="#183e61")
    axes[1].set_xlabel("Rank of protected span (memory width 32)")
    axes[1].set_ylabel("Error after one write (initial error = 1)")
    fig.savefig(directory / "tradeoffs.pdf")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--torch-check", action="store_true")
    args = parser.parse_args()
    seeds = list(range(20))
    result = {"date": "2026-09-08", "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()},
              "seeds": seeds, "interference": interference(seeds), "mediator": mediator_comparison(seeds),
              "lifetime_revision": lifetime_and_revision(), "capacity": capacity(seeds)}
    if args.torch_check:
        result["torch_check"] = torch_check()
    result["code_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ["love.py", "love_torch.py", "experiments.py"]}
    for record in result["interference"]["rows"]:
        assert record["max_certificate_excess"] < 1e-7
    # The exact constrained solution must beat each feasible approximation.
    grouped = {}
    for row in result["mediator"]["rows"]:
        grouped.setdefault((row["seed"], row["budget"]), {})[row["method"]] = row["objective"]
    for methods in grouped.values():
        assert methods["qp"] <= min(methods["directional"], methods["clip"]) + 1e-7
    assert result["mediator"]["max_kkt_stationarity_residual"] < 1e-5
    (ROOT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    figures(result)
    print(json.dumps({"interference": result["interference"]["summary"], "lifetime_revision": result["lifetime_revision"],
                      "kkt": result["mediator"]["max_kkt_stationarity_residual"], "torch_check": result.get("torch_check")}, indent=2))


if __name__ == "__main__":
    main()
