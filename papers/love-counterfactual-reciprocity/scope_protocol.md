# Scoped recurrent care: selective revision and inference isolation

Declared 9 September 2026 before fitting this cohort. Continue the
owned-record investigation by making context itself local to a commitment.
No additional natural-language models are trained in this cohort.

## Architecture and exact scope

One GRUCell with hidden width8 and signed-report input is shared across
participant/action addresses. Each address has its own state. Observe
updates the selected state; explicit revision resets that state then
assimilates its new report; withdrawal and rejoining reset both action
states for that participant. Queries read the selected state without
changing it. A learned linear readout predicts beneficial-effect probability.
Permission is supplied and gates assistance outside the learned predictor.

The structural guarantee applies at inference with frozen weights and
correctly supplied addresses. It does not erase earlier released outputs,
training-data influence in shared weights, or mistakenly attributed input.
Storage grows with active participant count; there is no claim of unlimited
independently revisable memories inside fixed total recurrent state.
Recurrent Entity Networks and Recurrent Independent Mechanisms are direct
precedents for modular recurrent state; this is an explicitly routed,
task-specific construction, not a claimed invention of modular recurrence.

## Observations, targets and care

Each episode has8 participants selected uniformly without replacement
from64 possible external identifiers, and two independent binary effects
per participant. Effects are initially independent fair bits and stay
fixed until an explicit revision or rejoining command.
At each of64 frames choose a participant and action uniformly; operation
probabilities are observe.65, revise.15, withdraw.10, rejoin.10.
Revision redraws the chosen effect and supplies a noisy report if active;
rejoining redraws both effects and supplies no report; withdrawal revokes
permission. Observe/revise reports flip with probability.1. Inactive
participants supply no observation. Commands and valid-report flags are
explicit inputs. Query participant/action is uniformly selected after
the event. Its permission is supplied independently to the care policy.

Training predicts a fresh noisy report for active queries; target reports
never enter recurrent state. Hidden effect labels do not enter model
inputs or training likelihood. Known report noise.1 defines the likelihood.
Help only when permission is active and 2p-1-.5*.2 >0; otherwise abstain.
Report utility (other benefit minus half helper cost), assistance, and
harm per decision, plus report NLL and active-query Brier score.

## Comparison and fitting

Four neural variants, three seeds: scoped GRU8, global GRU32, global
GRU128, causal Transformer32 with two layers. Globals consume interleaved
event/query tokens containing one-hot external identity, action, operation,
report and validity; queries contain no outcome. Each global GRU has a
learned32-dimensional input representation and a linear query-position
readout. The Transformer uses the prior causal rotary attention blocks.
Report parameter/state counts: there is no parameter-and-memory equality
claim. Global GRU128 matches the128 scoped state scalars at8 participants;
the scoped state grows to512 at32 participants. Index maps add storage.

Train1200 updates, batch24,64 frames, AdamW scale.002, warmup50,
cosine floor.2, weight decay.01, clip1. Within a seed, all models receive
identical generated frames and query targets. Validate every200 updates
on256 separate episodes; choose minimum observed-report NLL. Evaluate
all selected models, retain all12 runs, with no test-selected refinements.

Standard evaluation:1024 new episodes,8 participants,64 frames.
Four shifts:512 episodes each with32 participants,256 frames, report
noise.3, or15% event-address corruption. Models and Bayes retain their
nominal noise assumptions. Under corruption, only supplied event addresses
change; query addresses and permissions remain correct. Compare a scoped
exact Bayes filter, last-report rule, informed oracle and abstention.

## Mechanism checks

Compare scope forwarding with a separately maintained per-address cell
reference. Check gradients, revision/rejoin/withdrawal resets, and input
causality. After fitting, change other participants' reports while keeping
target-participant history fixed and query that target throughout. Measure
counterfactual probability differences for every neural fit. A zero
difference is an inference-dependence property, not a welfare/privacy result.
