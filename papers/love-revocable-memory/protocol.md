# Independent protocol: Love Is All YOU Need

Frozen before inspecting any validation or test score in this experiment.

Question: does exact expiry of old key/value contributions improve a differentiable least-squares sequence layer, and can the same sufficient-statistic algebra implement an explicit right to revise a preference?

The term love denotes a proposed operational requirement: another participant can supply, replace, and withdraw a relation, while the computation continues to fit the remaining relations. It does not establish felt love, human welfare, or a new least-squares algorithm.

## Language experiment

Independently downloaded Tiny Shakespeare bytes, pinned commit and SHA-256 in data/manifest.json. Contiguous first 80% training, next 10% validation, last 10% test. No window crosses a split. Whole 256-way byte vocabulary; no vocabulary fit to held-out data.

Five models: full-prefix ridge, ridge with last 24 contributions, simplified gated-delta control, GRU, small causal Transformer. Two residual blocks, tied embedding/output weights, GELU MLP, fixed sinusoidal positions in every model. Widths 48/48/48/44/52 respectively, giving approximately matched parameter budgets. The gated-delta control implements the published recurrence, not the authors' optimized full architecture.

Seeds 0, 1, 2; 1,200 optimizer updates each; batch 8; context 96; AdamW learning rate .002, weight decay .01, warmup 50 updates, cosine to .2 times base rate, gradient clipping 1. No hyperparameter search. Separate minibatch RNG shared across variants. Validation every 200 updates over 128 evenly spaced nonoverlapping windows. Select the minimum validation checkpoint within each run. Test once after selection over all nonoverlapping 96-byte windows. Mean and sample standard deviation across three seeds; this is exploratory, not a powered superiority test.

Token budgets equal. Timings measured for this unoptimized CPU code under concurrent jobs; no GPU/kernel throughput claim. No prior experiment's checkpoints, architecture implementation, corpus or measured scores are used.

## Relational experiment

Known recipient IDs and authenticated edit events; each active recipient contributes one key/value pair. Compare a revocable aggregate to full recomputation on the exact same active set (correctness reference), append-only ridge, and a tuned-on-separate-seeds delta rule. A latest-value table receives the same edit events and is the required strong baseline: the ledger is not expected to beat exact lookup on known IDs.

Measure prediction error of active recipients, edit response, and refusal after withdrawal. Report capacity failures and feature-collision failures. Denial uses an explicit authorization mask shared by the baselines, not something inferred from a neural score. Revocation of fixed sufficient statistics is not removal of information from learned upstream neural weights.

## Claim boundary

Exact revocation and finite-window regression are established algebraic operations. The contribution, if useful, is an independently reproducible specification and falsification of a Rebis-inspired computational-care hypothesis. No result from this study alone establishes revolutionary performance or state of the art.

## Disclosed diagnostic added during the run

After the first seed-zero neural runs, an interpolated byte n-gram diagnostic was added to assess the strength of the small-model benchmark. Order 3/4/5 and interpolation 1/5/20 are selected on the same validation windows, then tested on the same nonoverlapping targets. This is a later diagnostic with more validation tuning and an unmatched parameter budget; it does not change the frozen neural protocol or determine a new architecture.
