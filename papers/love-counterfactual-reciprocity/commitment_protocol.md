# Independent continuation: owned evidence and associative mediation

Declared 9 September 2026 before fitting this cohort. This starts from
regularized least squares and record ownership, not the earlier feedback
projection or its measured results. Reuse is limited to the public corpus,
evaluation convention, and explicitly credited infrastructure.

## Operator and scope

For token-derived key k, value v, positive weight w, and retention a,
maintain A = a A_old + w k k^T and B = a B_old + w k v^T.
Read q^T (0.1 I + A)^-1 B. Full, diagonal, and scalar-preconditioned
variants share all trainable projections. Diagonal drops off-diagonal
entries of A only at read time; scalar uses trace(A)/4. The latter two
are geometric controls, not implementations of published KLA or DeltaNet.
This is discounted ridge regression with an undiscounted prior, not
a newly invented Kalman filter or a claim of calibrated uncertainty.

Six heads, four key coordinates, eight value coordinates at width48;
all heads normalize k and q to norm one, tanh values, sigmoid output
gates, softplus weights, and sigmoid retention initialized with bias3.
Every mixer has a shared architectural choice of causal depthwise
convolution of width3 before mixing. Two pre-normalized residual blocks
with width2D GELU feedforwards. Tied byte embeddings/output weights.
GRU uses width44, and Transformer width48 with four rotary-position
attention heads. Neither recurrent variant receives absolute positions.

## Trainable language-model comparison

Five variants (full, diagonal, scalar, GRU, Transformer), three fresh
seeds each, 1800 updates, batch12, length128, AdamW scale.002, warmup50,
cosine floor.2, weight decay.01, gradient clip1. Same sampled training
positions within a seed and same validation/checkpoint opportunities.
Official WikiText2 raw splits with the existing recorded byte transform;
verify the input file hashes before fitting. Validation every200updates,
256 nonoverlapping windows; test512 windows once after checkpoint selection.
Retain all fifteen runs. Report parameters, state, seed differences, and
runtime without treating concurrently measured runtime as a speed benchmark.
The corpus has been inspected in previous cohorts: this is exploratory
architecture development, not a fresh externally blinded benchmark.

The hypothesis is that full key geometry improves byte prediction over
both simpler geometry controls. No additional fit or hyperparameter search
is selected using this cohort's test results.

## Owned-record interpretation and independent mechanism study

A separate typed ledger records individually identified, context-independent
key/value contributions with weights and owners. Replacement removes the
old factor and inserts its successor; withdrawal removes all factors for
an owner. Compare incremental state to rebuilding solely retained records.
Context independence is necessary: a counterexample will demonstrate that
subtracting a contribution from a contextual neural model can leave
its influence inside later keys/values. No whole-language-model unlearning
or identity-authentication guarantee is claimed.

Use correlated random keys and noisy linear observations, with dimension8,
32 initial records, 16 value coordinates, and200 independent seeds.
Measure prediction error for full/diagonal/scalar ridge mediation on
independent query keys; measure replacement and withdrawal residuals.
Include an exact literal key-value dictionary as a strong reference for
known-key preference revision, with unknown keys returning abstention.
The geometry task tests associative generalization, not human welfare.

Verify the objective solution, serial/parallel/streaming equivalence,
causality, gradients, and withdrawal equality before fitting. Retain
counterexamples and negative results. Research precedents include Kalman
Linear Attention, Longhorn, linear attention, and exact data deletion.

## Declared mechanism follow-up

After the initial geometric results showed very large diagonal/scalar
errors under correlated keys, add a single nonnegative output gain to
each fixed-feature method. Fit that gain on its original32 observed
key/value records, without using any evaluation query targets. Retain
both raw and rescaled errors. This checks whether poor scalar magnitude
alone explains the apparent benefit of full geometry. It is an
exploratory follow-up and does not change any language fit or selection.
