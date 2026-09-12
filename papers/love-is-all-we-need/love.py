"""LOVE: lifetime-budgeted, obligation-preserving associative memory.

NumPy/SciPy reference for the paper. Float64; sequential; no optimized kernel.
Certificates concern these fixed-coordinate memory reads, not an entire model.
"""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import null_space
from scipy.optimize import LinearConstraint, minimize


@dataclass
class Commitment:
    key: np.ndarray
    target: np.ndarray
    initial_budget: float
    remaining: float
    spent: float = 0.0


def null_basis(anchors, dimension, tol=1e-10):
    """Columns span the complement of the anchors' column space."""
    if anchors.shape[1] == 0:
        return np.eye(dimension)
    return null_space(anchors.T, rcond=tol)


def qp_write(matrix, key, value, anchors, budgets, ridge=0.05):
    """Exact convex problem, solved numerically after rank-one reduction.

    min_D .5 ||D k - (v-Mk)||^2 + ridge/2 ||D||_F^2
    subject to ||D a_j|| <= b_j. SLSQP optimality is numerical, not formal.
    Zero budgets become equalities by nullspace reduction.
    """
    if ridge <= 0:
        raise ValueError("ridge must be positive")
    error = value - matrix @ key
    norm = np.linalg.norm(error)
    if norm < 1e-14:
        return np.zeros_like(matrix)
    hard = budgets <= 1e-10
    basis = null_basis(anchors[:, hard], key.size)
    if basis.shape[1] == 0:
        return np.zeros_like(matrix)
    k = basis.T @ key
    soft = basis.T @ anchors[:, ~hard]
    bounds = budgets[~hard]
    hessian = np.outer(k, k) + ridge * np.eye(k.size)
    linear = norm * k
    if not bounds.size:
        z = np.linalg.solve(hessian, linear)
    else:
        result = minimize(
            lambda z: 0.5 * z @ hessian @ z - linear @ z,
            np.zeros(k.size), jac=lambda z: hessian @ z - linear,
            constraints=[LinearConstraint(soft.T, -bounds, bounds)],
            method="SLSQP", options={"ftol": 1e-12, "maxiter": 300},
        )
        if not result.success:
            raise RuntimeError(f"LOVE QP failed: {result.message}")
        z = result.x
        # Remove a possible last-bit feasibility violation without hiding failure.
        violation = np.max(np.abs(soft.T @ z) - bounds)
        if violation > 1e-7:
            raise RuntimeError(f"LOVE QP infeasible: {violation}")
        usage = np.abs(soft.T @ z)
        ratios = np.divide(bounds, usage, out=np.ones_like(usage), where=usage > 0)
        z = z * min(1.0, float(ratios.min()))
    return np.outer(error / norm, basis @ z)


def directional_write(matrix, key, value, anchors, budgets, ridge=0.05,
                      strength=1.0, project=True):
    """Feasible rank-one proposal; not the full constrained optimum.

    Zero-budget anchors are projected out. Positive-budget anchors define a
    soft quadratic metric. A scalar mediator limits actual directional damage.
    """
    error = value - matrix @ key
    hard = budgets <= 1e-10
    basis = null_basis(anchors[:, hard], key.size) if project else np.eye(key.size)
    if basis.shape[1] == 0:
        return np.zeros_like(matrix)
    k = basis.T @ key
    soft = basis.T @ anchors[:, ~hard]
    weights = strength / (budgets[~hard] ** 2 + 0.01)
    metric = ridge * np.eye(k.size) + (soft * weights) @ soft.T
    p = np.linalg.solve(metric, k)
    direction = basis @ p / (1.0 + k @ p)
    delta = np.outer(error, direction)
    if budgets.size:
        usage = np.linalg.norm(delta @ anchors, axis=0)
        # Hard constraints are already exact in real arithmetic. Ignore only
        # roundoff-size usage; significant hard violations reject the proposal.
        if np.any(hard & (usage > 1e-8)):
            return np.zeros_like(matrix)
        soft_usage = usage[~hard]
        ratios = np.divide(budgets[~hard], soft_usage,
                           out=np.ones_like(soft_usage), where=soft_usage > 0)
        gamma = min(1.0, float(ratios.min())) if ratios.size else 1.0
        delta *= gamma
    return delta


class LoveMemory:
    """Bounded ledger; admission and revocation are explicit caller actions."""
    def __init__(self, key_dim, value_dim, capacity=8, ridge=0.05,
                 solver="directional", matrix=None, strength=1.0):
        if key_dim <= 0 or value_dim <= 0 or capacity < 0 or ridge <= 0:
            raise ValueError("invalid dimensions, capacity, or ridge")
        if solver not in {"directional", "qp", "clip"}:
            raise ValueError("unknown solver")
        self.matrix = np.zeros((value_dim, key_dim)) if matrix is None else np.array(matrix, dtype=float, copy=True)
        if self.matrix.shape != (value_dim, key_dim) or not np.isfinite(self.matrix).all():
            raise ValueError("invalid initial matrix")
        self.capacity, self.ridge, self.solver = capacity, ridge, solver
        self.strength = strength
        self.commitments = {}
        self.next_id = 0

    def _vector(self, value, size):
        x = np.asarray(value, dtype=float)
        if x.shape != (size,) or not np.isfinite(x).all():
            raise ValueError("wrong shape or non-finite vector")
        return x

    def read(self, key):
        return self.matrix @ self._vector(key, self.matrix.shape[1])

    def protect(self, key, budget=0.0):
        if len(self.commitments) >= self.capacity:
            raise ValueError("ledger full: explicitly revoke a commitment first")
        if not np.isfinite(budget) or budget < 0:
            raise ValueError("budget must be finite and nonnegative")
        key = self._vector(key, self.matrix.shape[1]).copy()
        ident = self.next_id
        self.next_id += 1
        self.commitments[ident] = Commitment(key, self.read(key).copy(), float(budget), float(budget))
        return ident

    def revoke(self, ident):
        return self.commitments.pop(ident)

    def write(self, key, value):
        key = self._vector(key, self.matrix.shape[1])
        value = self._vector(value, self.matrix.shape[0])
        records = list(self.commitments.values())
        anchors = np.column_stack([r.key for r in records]) if records else np.empty((key.size, 0))
        budgets = np.array([r.remaining for r in records])
        if self.solver == "qp":
            delta = qp_write(self.matrix, key, value, anchors, budgets, self.ridge)
        else:
            delta = directional_write(self.matrix, key, value, anchors, budgets,
                                      self.ridge, self.strength if self.solver != "clip" else 0,
                                      project=self.solver != "clip")
        candidate = self.matrix + delta
        actual_delta = candidate - self.matrix
        spend = np.linalg.norm(actual_delta @ anchors, axis=0)
        if np.any(spend > budgets + 1e-8):
            raise RuntimeError("write violates numerical feasibility tolerance")
        before = np.linalg.norm(value - self.matrix @ key) ** 2
        after = np.linalg.norm(value - candidate @ key) ** 2
        self.matrix = candidate
        for record, cost in zip(records, spend):
            record.spent += float(cost)
            record.remaining = max(0.0, record.remaining - float(cost))
        return {"before": float(before), "after": float(after),
                "write_norm": float(np.linalg.norm(actual_delta)), "spend": spend.tolist()}

    def certificates(self):
        return [{"id": i, "budget": r.initial_budget, "remaining": r.remaining,
                 "spent": r.spent, "drift": float(np.linalg.norm(self.read(r.key) - r.target))}
                for i, r in self.commitments.items()]

