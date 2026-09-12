# Closed-loop counterfactual care

Declared before fitting or inspecting results for this cohort, 8 September 2026.
This extends the existing evidence model to action-dependent observation histories.

## Environment and objective

Four hidden binary effects independently redraw with probability .04 per step.
An episode lasts 64 steps. At each step the agent can wait, query one effect,
or perform one assistance action. Query and assistance both require the
corresponding supplied permission bit (independent probability .85).
Only the selected query/assistance yields a report, flipped with probability .1.
Waiting yields no report. The observation history now depends on the policy.
Effects evolve exogenously: interventions change observations and welfare,
not the preference-transition law. Queries are simulated answers about an
effect, with the same noise channel as assistance feedback.

Assistance pays helper cost [.20,.25,.30,.35]; a query costs .05; waiting is free.
The planning objective is other benefit minus .5 helper cost minus 2 harmful
interventions. A helpful intervention gives other benefit +1; a harmful one -1.
Expected immediate assistance score is therefore 4p-3-.5 cost.
This explicitly changes the objective from previous cohorts. Report benefit,
helper cost, additional harm penalty, both utilities, and query/help/harm rates.

## Recurrent counterfactual computation

State consists of a recurrent neural history state and a four-number belief.
Known initial belief is .5. At a decision, apply the predictor's streaming
step to nine possible next observations: blank, or each action with either
report. Both planning variants use the same known no-observation drift
c=(1-h)p+.5h and report probabilities pi=.1+.8p[action].

Raw planning uses the predicted report-conditioned next beliefs directly.
Coherent planning projects each pair (r_plus,r_minus) to the nearest pair
under weighted squared distance, constrained to [0,1] and
pi q_plus + (1-pi) q_minus = c, coordinatewise.
The closed form preserves a clipped contrast:
d=clip(r_plus-r_minus,
       max(-c/(1-pi),(c-1)/pi),
       min((1-c)/(1-pi),c/pi));
q_plus=c+(1-pi)d, q_minus=c-pi*d.

After actual feedback, carry the corresponding neural branch state and
the corresponding raw/projected belief into the next decision. Blank
feedback advances neural state and uses the common drift belief.
The projection is part of the inference recurrence, not only a hypothetical
score correction. The predictor itself is trained by observed-report likelihood;
planning and projection are analytic and are not claimed to be end-to-end
reinforcement-learning gradients.

Use two-step receding-horizon planning. Future permission bits are averaged
analytically; at the final episode step there is no continuation value.
Controls: raw planning, coherent planning, and a periodic-query policy that
queries the permitted effect of largest p(1-p) every fourth step and otherwise
acts myopically. The periodic control uses raw forecast updates.
Known-model Bayes controls use the same action set/objective with exact
two-step and three-step planning, plus periodic querying. Add a fully informed
oracle and unconditional abstention.

## Training

Nine newly initialized care predictors: evidence/evidence_sum/evidence_gru,
three seeds, widths 32/32/28, two layers, no positions. The input remains a
five-number token: previous action one-hot and signed report; all zeros for
no report. Output predicts the four current effects. Training sees only
observed reports, through the known noise likelihood.

For each fit, generate a fixed 1024-episode randomized behavior pool.
Behavior waits with probability .2, otherwise samples uniformly among eight
query/help choices, with prohibited choices replaced by waiting.
At updates 200/400/600/800/1000 collect 256 new episodes with the current
coherent planner and a .25 probability of a random permitted query.
Keep at most 1024 recent self-generated episodes. Sample half of each batch
from the fixed pool and half from this replay pool when available.
Train for 1200 updates, batch32,length64,AdamW lr .002, the same warmup/cosine,
weight decay and clipping as earlier cohorts. Select the minimum report NLL
on 512 independent randomized-behavior validation episodes, every200 updates.
No policy test score or hidden preference selects checkpoints.
Report actual observed training targets, since observation counts vary.

## Evaluation and verification

For every frozen predictor evaluate all three policies on 2048 fresh
standard episodes (seed 7100001), and 512 each of five shifts:
hazard .15, report noise .3, stable preferences, length128, query cost .5
(seed7100002). Both neural planners retain assumed h=.04 and eta=.1 under
shifts. Bayes controls also retain those parameters: they are exact only for
the assumed model, not oracle-parameter shift controls.
All policies receive identical exogenous truth/report/permission arrays
within a condition but see only the observations their choices reveal.
Report paired episode differences and standard errors without treating
multiple fitted models on shared worlds as independent worlds.

Record pre/post projection coherence errors. Verify the projection's
feasibility and weighted least-squares optimality, exact Bayes coherence,
expected-permission value against sixteen-mask enumeration, horizon-two
Bellman scores against explicit enumeration, and hidden-state branch
selection against direct streaming. Include a counterexample showing
coherence alone does not imply a correct belief or beneficial action.

The earlier uniform-observation risk certificate does not apply to these
adaptive observation policies. No new population harm certificate is claimed.
No language models are retrained in this cohort; previous text results remain.

## Exploratory depth follow-up

Declared after inspecting the completed seed-zero raw/reconciled comparisons
and the Bayesian controls. Reconciliation reduced utility as well as harm;
the three-step Bayesian planner exceeded the two-step reference; the
reconciled two-step controller abstained throughout with query cost .5.

Without changing weights or selecting checkpoints, evaluate raw and
reconciled neural planning with three-step lookahead on all nine predictors.
Use the same standard and expensive-query worlds. Retain both depths.
This is an exploratory reuse of inspected test worlds, not a fresh
confirmation or a new training cohort. Report increased candidate-state
work and avoid claiming a free improvement from deliberation.
