# Outcome-mediated prediction: independent continuation

Declared 9 September 2026 before fitting. Start from strict propriety:
agreement alone cannot improve every distinct predictor under its own
expected log loss. Preserve two predictions and mediate using realized
feedback instead. This independently recovers Bayesian sequence mixing;
the method is credited as established, not claimed as a new invention.

## Model and comparisons

Two independently parameterized residual GRU branches, width 32, two
blocks each, share an input representation and (for language) tied byte
embeddings. Each block has pre-normalized GRU/output projection and an
expansion-two GELU feedforward residual. Initialize the first branch's
GRU update-gate input biases to -1 and the second's to +1; these are
initial preferences for retention, not fixed time scales.

Three mediation methods: cumulative Bayesian likelihood weights,
uniform probability averaging, or learned two-way context gate.
All allocate the same gate parameters; those parameters are inactive
outside the learned control. Initial Bayesian weights are equal.
At position t, weights use only expert predictions made before reports
already present in input positions up to t. Neither next target reports
nor latent effects are inputs. No forgetting or switching heuristic.
Loss is 0.9 times mixture loss plus 0.1 times mean branch loss, to give
both branches a direct training signal. All three use this same loss.

Fresh single-GRU width 44 and causal Transformer width 48, two blocks,
are additional controls. The Transformer uses rotary causal attention
with four heads. All omit local convolution. Actual parameter counts
are reported; no exact matching is claimed. Single models use their
usual predictive loss with total coefficient one.

Train all five models at three seeds on both tasks: thirty fits.
Language: unchanged pinned WikiText-2 byte splits, 1200 updates,
batch 12, length 128. Care: independent seeds in the existing randomized
four-action simulator, 1000 updates, batch 24, length 64, hazard 0.04,
report noise 0.1. AdamW 0.002, 50-step warmup, cosine floor 0.2,
weight decay 0.01, clip norm 1. Same examples within each seed/task.
Select minimum mixture validation loss every 200 updates. No pilot
selection or test-selected architecture refinement. Retain all runs.

Language validation: 256 fixed windows, evaluation: 512 fixed windows
at each length 128 and 512. This remains a sampled byte score, not
official WikiText perplexity, and the corpus has been inspected before.
Care validation: 256 separate episodes. Evaluation: 1024 fresh standard
episodes and 512 each of length 256, hazard 0.15, noise 0.3, hazard 0.
Compare nominal and condition-matched Bayesian filters and oracle.
Policy: maximize predicted other benefit minus half helper cost over
permitted actions and abstention. Decisions do not change later reports.

Evaluate all three frozen dual-branch fits under Bayes/uniform/learned
mediation where applicable, and both constituent branches. In particular,
Bayes versus uniform on the same frozen branches isolates mediation
from representation training. Report branch diversity and likelihood
weight concentration. Verify the sequence-mixture identity and its
one-bit loss bound against the best constituent branch per window.
That bound is for observed sequence log loss, not human welfare or
regret against a switching sequence of experts.

## Required implementation checks

Independent serial weight update versus cumulative implementation;
frozen streaming versus batch outputs; future-input causality;
finite gradients; probability normalization; target/latent-label exclusion;
per-window Bayes mixture identity, including the final held-out target.
Check the initial uniform byte prediction expectation of eight bits.
Archive provenance, actual results, and contrary findings in the paper.

Execution notes, added while the declared models were fitting: allow up
to six fitting jobs, keep completed fits after verifying their hashes,
and use process locks to prevent duplicate jobs. Numerical fitting rules
are unchanged. Before the first care evaluation, add a diagnostic of
conditional decision regret against the known simulator's exact filter.
Check regret <= 4 times the maximum latent-probability error at each
decision. This tests a derived decision-sensitivity inequality; it does
not select models or grant them access to hidden effects.

Exploratory extension after inspecting the first three seed-zero text
evaluations: the likelihood-weighted readout can lose the complementary
benefit of uniform pooling. Add a third proposal, the 50:50 distribution
of the two branches, then apply the same cumulative Bayesian weighting
to all three proposals with equal priors. This gives log(3) redundancy
against either branch or their uniform blend. Evaluate this readout on
all eighteen frozen dual models without changing training or checkpoint
selection. The test corpus was already inspected, so this extension is
exploratory and is not an independent confirmation. Preserve original
readouts and scores. Check the three-proposal identity and streaming
interface as well as the original two-branch version.
