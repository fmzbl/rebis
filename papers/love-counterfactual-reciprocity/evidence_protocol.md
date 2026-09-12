# Evidence and accountable care continuation

Declared before training or inspecting scores for this cohort, 8 September 2026.
Earlier cohorts remain historical evidence, not premises that this mechanism works.

## Independent hypothesis

Maintain a discounted numerator N and evidence mass D in each feature:
N_t = a_t N_(t-1) + (1-a_t) w_t v_t,
D_t = a_t D_(t-1) + (1-a_t) w_t,
N_0 = 0, D_0 = 1. Read N_t / D_t (numerical floor 1e-6).
Current-input projections produce v=tanh(raw), a=sigmoid(raw), and
w=softplus(raw)+1e-4; retention bias is 2 and weight bias is 0.
This is discounted normalized evidence aggregation, with established
precedents in RWKV, Aaren, and minimal RNNs. Evidence mass is not calibrated
epistemic uncertainty. The future observation loss learns write influence;
we do not label every learned influence as an actual human preference.

Train a matched unnormalized variant that reads N directly. Its weights,
retention, values, parameter count, and initialization are identical.
It needs only N at inference; normalization needs N and D.
The third control is a freshly trained GRU without positional encoding.
All three omit explicit positions. No protected-memory implementation is used.

## Training

Three kinds (evidence, evidence_sum, evidence_gru), three seeds (0,1,2),
two tasks: eighteen new runs. Language widths 48/48/44; care widths 32/32/28.
Use the existing two-layer residual scaffold, tied byte embeddings, AdamW,
training batches, data, and validation selection. Language: 1800 updates,
batch 12, length 128. Care: 1200 updates, batch 32, length 64.
No hyperparameter sweep. Retain every completed run.
Report all three seed means and differences. These are small exploratory
experiments on an already inspected corpus, not an untouched confirmatory
benchmark or a claim of superiority over modern Transformers.

## Accountable assistance

After fitting each care model, freeze it. Fit a policy threshold using an
independent calibration population, not the previous validation/test episodes.
Candidate thresholds are 0.50, 0.525, ..., 0.975, plus unconditional abstention
(represented by threshold 1). The base utility remains benefit minus half
helper cost, constrained by supplied permission.

The calibration interface receives only history, costs, permission, the next
uniformly randomized observed action, and its noisy report. No hidden
preference labels may enter threshold selection.

For selected action a, observation action A, and report Y with noise eta=.1,
Z = assist * 4 * 1[A=a] * ((1-Y)-eta)/(1-2 eta).
This is an unbiased estimate of latent harmful intervention per decision
under the simulator's randomization and known symmetric noise. It lies
in [-0.5, 4.5]. Average within each length-64 episode before calibration;
the independent unit is an episode, never a correlated time step.

Use n=8192 independent calibration episodes, seed 1700001.
For each of 21 policies and nine frozen models, form an empirical Bernstein
upper confidence bound:
mean(Z) + sqrt(2 sample_variance(Z) log(2 M/.05)/n)
        + 7 * 5 * log(2 M/.05)/(3(n-1)), M=21*9.
Treat unconditional abstention as exactly zero risk. Select the lowest
threshold with upper bound <= .05. Selection of the lowest threshold
does not assume risk monotonicity: all policies have simultaneous bounds.
The guarantee is over the independent calibration episodes, conditional on
the trained models, for population mean harm under the same distribution.
It is not conditional-on-assistance harm, an individual guarantee, or a
distribution-shift guarantee.

Evaluate selected and unthresholded policies on 8192 fresh standard episodes,
seed 1800001. Also evaluate them in four prespecified shifts: hazard .15,
observation noise .3, stable preferences, and sequence length 256, with
512 episodes each, seed 1800002. Freeze the calibrated threshold across shifts.
Report benefit, cost, utility, harm per decision, harm among assistance,
help rate, and permission violations. Use episode-level standard errors.
Include GRU and unnormalized controls so the policy wrapper is not credited
as an advantage of the normalized memory. Calibration must also report
the difference between the observable harm estimate and hidden-label harm,
but hidden labels are diagnostic only and cannot select thresholds.

## Verification and sources

Verify normalized discounted sums against explicit unrolling, convex-hull
bound, influence derivative, streaming equality, causality, and gradients.
Verify the inverse-propensity/noise correction by exact finite enumeration.
Retrieve and analyze RWKV, Aaren, Learn then Test, and the empirical Bernstein
bound paper. Produce diagrams and include negative results in the final paper.
