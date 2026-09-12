"""LOVE cooperative equilibrium memory: reverse-KL robust regression.

Independent research implementation. K has shape [relationships, key_dim],
V [relationships, value_dim]. Objective and dual are specified in paper.tex.
"""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq


def weighted_fit(keys, values, weights, ridge):
    gram = keys.T @ (weights[:, None] * keys) + ridge * np.eye(keys.shape[1])
    matrix = np.linalg.solve(gram, keys.T @ (weights[:, None] * values))
    error = keys @ matrix - values
    loss = 0.5 * np.sum(error ** 2, axis=1)
    return matrix, gram, error, loss


@dataclass
class Equilibrium:
    matrix: np.ndarray
    weights: np.ndarray
    losses: np.ndarray
    gap: float
    stationarity: float
    iterations: int


def reciprocal_scales(keys, values, ridge=0.01, threshold=0.5):
    """Leave-one-out discrepancy scales for a uniform fixed-weight ridge fit."""
    keys, values = np.asarray(keys, dtype=float), np.asarray(values, dtype=float)
    if not len(keys) or ridge <= 0 or threshold <= 0:
        raise ValueError("nonempty bank, positive ridge and threshold required")
    _, gram, error, _ = weighted_fit(keys, values, np.full(len(keys), 1 / len(keys)), ridge)
    leverage = np.sum(keys * np.linalg.solve(gram, keys.T).T, axis=1) / len(keys)
    residual = error / np.maximum(1 - leverage, 1e-8)[:, None]
    return np.sqrt(1 + np.sum(residual ** 2, axis=1) / threshold ** 2)


def solve(keys, values, prior=None, temperature=0.1, ridge=0.01,
          tolerance=1e-9, max_iterations=100):
    """Damped Newton on the strictly concave simplex dual; double precision."""
    keys, values = np.asarray(keys, dtype=float), np.asarray(values, dtype=float)
    if keys.ndim != 2 or values.ndim != 2 or keys.shape[0] != values.shape[0] or not len(keys):
        raise ValueError("expected nonempty compatible matrices")
    if not np.isfinite(keys).all() or not np.isfinite(values).all() or temperature <= 0 or ridge <= 0:
        raise ValueError("finite inputs, positive temperature and ridge required")
    n = len(keys)
    prior = np.full(n, 1 / n) if prior is None else np.asarray(prior, dtype=float)
    if prior.shape != (n,) or not np.isfinite(prior).all() or np.any(prior <= 0):
        raise ValueError("prior must be strictly positive")
    prior = prior / prior.sum()
    weights = prior.copy()

    def objective(w):
        matrix, gram, error, loss = weighted_fit(keys, values, w, ridge)
        dual = w @ loss + ridge * np.sum(matrix ** 2) / 2 + temperature * (prior @ np.log(w / prior))
        return dual, matrix, gram, error, loss

    for iteration in range(max_iterations):
        dual, matrix, gram, error, loss = objective(weights)
        gradient = loss + temperature * prior / weights
        residual = gradient - gradient.mean()
        if np.max(np.abs(residual)) < tolerance:
            break
        similarity = keys @ np.linalg.solve(gram, keys.T)
        curvature = similarity * (error @ error.T) + np.diag(temperature * prior / weights ** 2)
        system = np.zeros((n + 1, n + 1))
        system[:n, :n] = curvature
        system[:n, n] = system[n, :n] = 1
        direction = np.linalg.solve(system, np.r_[gradient, 0])[:n]
        negative = direction < 0
        step = min(1.0, 0.99 * np.min(-weights[negative] / direction[negative])) if negative.any() else 1.0
        slope = gradient @ direction
        for _ in range(40):
            candidate = weights + step * direction
            new_dual = objective(candidate)[0]
            if new_dual >= dual + 1e-4 * step * slope - 1e-14:
                break
            step *= 0.5
        else:
            raise RuntimeError("equilibrium line search did not converge")
        weights = candidate / candidate.sum()
    dual, matrix, _, _, loss = objective(weights)
    gradient = loss + temperature * prior / weights
    stationarity = float(np.max(np.abs(gradient - gradient.mean())))
    top = float(loss.max())
    # The root lies in (max(loss), max(loss)+temperature].
    lower = np.nextafter(top, np.inf)
    upper = top + temperature
    s = brentq(lambda s: temperature * np.sum(prior / (s - loss)) - 1,
               lower, upper * (1 + 1e-14) + 1e-15, xtol=1e-14)
    primal = s - temperature - temperature * (prior @ np.log((s - loss) / temperature)) + ridge * np.sum(matrix ** 2) / 2
    gap = float(primal - dual)
    if gap > 1e-7 or stationarity > 1e-6:
        raise RuntimeError(f"unconverged equilibrium: gap={gap}, stationarity={stationarity}")
    return Equilibrium(matrix, weights, loss, gap, stationarity, iteration + 1)


class RelationshipMemory:
    """Application-addressed relationship slots, with explicit replace/delete.

    A repeated identity replaces its pair. No automatic truth or salience policy.
    Full-bank insertions are rejected. Reads are linear in the fitted key space.
    """
    def __init__(self, key_dim, value_dim, capacity=32, temperature=0.1, ridge=0.01,
                 reciprocal=False, threshold=0.5):
        self.key_dim, self.value_dim, self.capacity = key_dim, value_dim, capacity
        self.temperature, self.ridge = temperature, ridge
        self.reciprocal, self.threshold = reciprocal, threshold
        self.records = {}
        self.matrix = np.zeros((key_dim, value_dim))
        self.last_equilibrium = None

    def put(self, identity, key, value, priority=1.0):
        key, value = np.asarray(key, dtype=float), np.asarray(value, dtype=float)
        if key.shape != (self.key_dim,) or value.shape != (self.value_dim,):
            raise ValueError("wrong relationship dimensions")
        if priority <= 0 or not np.isfinite(priority):
            raise ValueError("priority must be positive and finite")
        if identity not in self.records and len(self.records) >= self.capacity:
            raise ValueError("relationship bank full")
        candidate = dict(self.records)
        candidate[identity] = (key.copy(), value.copy(), priority)
        self._commit(candidate)

    def delete(self, identity):
        candidate = dict(self.records)
        del candidate[identity]
        self._commit(candidate)

    def _commit(self, candidate):
        if candidate:
            keys, values, prior = zip(*candidate.values())
            keys, values = np.stack(keys), np.stack(values)
            if self.reciprocal:
                scales = reciprocal_scales(keys, values, self.ridge, self.threshold)
                keys, values = keys / scales[:, None], values / scales[:, None]
            fit = solve(keys, values, np.array(prior), self.temperature, self.ridge)
            self.matrix, self.last_equilibrium = fit.matrix, fit
        else:
            self.matrix = np.zeros((self.key_dim, self.value_dim))
            self.last_equilibrium = None
        self.records = candidate

    def read(self, query):
        return np.asarray(query) @ self.matrix


def fit_torch(keys, values, prior=None, temperature=0.1, ridge=0.01, iterations=8):
    """Batched differentiable damped-Newton approximation, not certified exact.

    Fixed iteration count and finite Armijo search. The tested model uses this
    unrolled graph. Branch decisions are discrete; derivatives are local.
    """
    import torch
    batch, n, d = keys.shape
    if prior is None:
        prior = keys.new_full((batch, n), 1 / n)
    prior = prior / prior.sum(-1, keepdim=True)
    weights = prior.clone()
    eye = torch.eye(d, dtype=keys.dtype, device=keys.device)

    def state(w):
        gram = keys.transpose(1, 2) @ (w.unsqueeze(-1) * keys) + ridge * eye
        matrix = torch.linalg.solve(gram, keys.transpose(1, 2) @ (w.unsqueeze(-1) * values))
        error = keys @ matrix - values
        losses = error.square().sum(-1) / 2
        objective = (w * losses).sum(-1) + ridge * matrix.square().sum((1, 2)) / 2 + temperature * (prior * (w / prior).log()).sum(-1)
        return matrix, gram, error, losses, objective

    for _ in range(iterations):
        matrix, gram, error, losses, dual = state(weights)
        gradient = losses + temperature * prior / weights
        similarity = keys @ torch.linalg.solve(gram, keys.transpose(1, 2))
        curvature = similarity * (error @ error.transpose(1, 2)) + torch.diag_embed(temperature * prior / weights.square())
        ones = keys.new_ones((batch, n, 1))
        top = torch.cat([curvature, ones], dim=2)
        bottom = torch.cat([ones.transpose(1, 2), keys.new_zeros((batch, 1, 1))], dim=2)
        system = torch.cat([top, bottom], dim=1)
        rhs = torch.cat([gradient, keys.new_zeros((batch, 1))], dim=1)
        direction = torch.linalg.solve(system, rhs.unsqueeze(-1))[:, :n, 0]
        ratios = torch.where(direction < 0, -0.99 * weights / direction.clamp(max=-1e-30), weights.new_full(weights.shape, float('inf')))
        step = ratios.min(-1).values.clamp(max=1)
        slope = (gradient * direction).sum(-1)
        for _ in range(12):
            candidate = weights + step.unsqueeze(-1) * direction
            new_dual = state(candidate)[-1]
            accepted = new_dual.detach() >= (dual + 1e-4 * step * slope).detach() - 1e-12
            step = torch.where(accepted, step, step * 0.5)
            if bool(accepted.all()):
                break
        weights = weights + step.unsqueeze(-1) * direction
        weights = weights / weights.sum(-1, keepdim=True)
    return state(weights)[0], weights
