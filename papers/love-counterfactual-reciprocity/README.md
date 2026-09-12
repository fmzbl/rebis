# love is all you need

**Evidence, Reciprocal Memory, and Accountable Computational Care**

[Paper](love-is-all-you-need.pdf) · [Latest comparisons](results/mediation_summary.json) · [Ridge language results](results/commitment_summary.json) · [Original protocol](protocol.md)

This study trains models to estimate how four possible actions would affect a simulated participant, then chooses actions using predicted benefit, helper cost, and explicit permission. It now includes both fixed observation histories and a closed-loop agent that chooses when to ask, assist, or wait. Training receives observed action outcomes, without the hidden preference vectors used for evaluation.

Two recurrent operators implement different computational interpretations of reciprocity:

- **Exchange:** two state proposals constrain one another through a closed-form implicit solve.
- **Reflection:** a gated two-dimensional Householder map permits reversal while controlling the transition norm.

Both use established mathematical mechanisms. The paper credits linear surrogate RNNs, minimal RNNs, and Householder-based recurrent research. Neither an evocative name nor a small benchmark win establishes a revolutionary Transformer replacement.

## What was trained

One hundred twenty-six complete training runs across seven cohorts. The original thirty use
five architectures × three seeds × two tasks. Controls are an uncoupled
recurrence, GRU, and causal Transformer.

The protected-memory continuation adds twelve models in a separate cohort:
two memory variants × three seeds × two tasks. Its results and derivation
are reported separately from the original thirty.

The independent evidence cohort adds eighteen fits: normalized evidence,
a parameter-matched unnormalized sum, and a newly fitted GRU, each with
three seeds on both tasks. These models omit positional inputs. The care
GRU repeats the original configuration and serves as a replication control.

The closed-loop cohort adds nine care predictors trained with a mixture of
randomized histories and feedback collected by their own controllers.
No additional language models are trained in that cohort.

The independent ridge cohort adds fifteen language models: full, diagonal,
and scalar memory geometry, GRU, and Transformer, each with three seeds.
They share a causal local convolution and tied input/output embeddings.
The literature audit identifies the full recurrence as Mesa-style memory;
the core update is established prior work.

The scoped-care cohort adds twelve predictors: a scoped GRU, two global
GRUs, and a causal Transformer, each with three seeds. It uses a separate
typed simulation with multiple participants and two action fields each.
No additional natural-language model is trained in this cohort.

The independent outcome-mediation cohort adds thirty fresh fits: three
dual-branch readouts, a single GRU, and a causal Transformer, each at three
seeds on both language and care. A further readout preserves the uniform
blend as a third proposal; it changes frozen inference and adds no fit.

- **Language:** fresh official WikiText-2-raw-v1; approximately 50,000 parameters; 2,764,800 predicted training bytes per run.
- **Care, first three cohorts:** approximately 17,000 parameters; 2,457,600 observed-outcome predictions per run; 2,560 shared evaluation episodes per model across five conditions. The closed-loop cohort instead learns from roughly 1.9 million observed targets per fit and is evaluated on 2,048 standard worlds plus five shifts of 512 worlds each.

All checkpoints are in checkpoints/. Each has a corresponding JSON result with its selected step, configuration, curve, scores, and checkpoint hash.

Language and care use separately trained weights and different input/output heads. The byte model has not been trained to understand or act on human welfare.

The language score uses 512 fixed, nonoverlapping 128-byte windows from the official test split. It is a **sampled byte score**, not official word-level WikiText perplexity. Models are trained briefly and are not fluent assistants.

The first three care cohorts use fixed randomized observation histories.
Their policy choices do not change subsequent observations. Those results
are **offline one-step counterfactual care**. The fourth cohort evaluates
action-dependent observations; all cohorts remain simulations.

## Measured results

Three-seed means on identical held-out observations:

| Architecture | Text bits/byte ↓ | Simulated care utility ↑ |
|---|---:|---:|
| Reciprocal exchange | 2.682 | 0.5862 |
| Uncoupled recurrence | 2.694 | 0.5857 |
| Gated reflection | 2.668 | 0.5860 |
| GRU | **2.574** | **0.5882** |
| Small Transformer | 3.152 | 0.5792 |

Reflection improves text prediction over exchange in each paired seed. The GRU remains stronger. These fixed-budget, small-model results do not establish state of the art or superiority over modern Transformers.

In the standard care condition, exchange produces mean other benefit **0.6949**, pays helper cost **0.2174**, and achieves utility **0.5862**. Exact Bayesian filtering achieves **0.5902**. Exchange causes harmful interventions on **8.17% of all decisions**, despite positive average benefit; supplied permission masks are always obeyed. The uncoupled control performs similarly, so the care results do not establish a distinct benefit from reciprocal exchange.

[Full scores and seed variation](results/summary.json) · [Selection history](protocol.md)

## Run a trained model

The existing session environment is /tmp/rebis-love-env/bin/python. For another environment:

~~~bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python src/stream.py --task care --kind exchange
python src/stream.py --task language --kind reflection --prompt 'The '
~~~

The care example uses synthetic observations. It estimates positive effects for two actions, but one is prohibited by the supplied permission mask. The decision therefore uses the permitted alternative.

[Saved care demonstration](results/demo_care.txt) · [Saved generated text](results/demo_language.txt)

The recurrent models implement a real per-step interface:

~~~python
import torch
import sys
sys.path.insert(0, "src")
from stream import load

model = load("care", "exchange")
state = None
with torch.no_grad():
    # Action 0, followed by a positive report.
    observation = torch.tensor([[1., 0., 0., 0., 1.]])
    logits, state = model.step(observation, state)
    probability_of_benefit = logits.sigmoid()
~~~

These examples run from this directory. Inference under torch.no_grad() keeps a fixed number of recurrent state values per layer. The Transformer control uses full-sequence evaluation.

## Reproduce the experiments

~~~bash
python src/suite.py care
python src/suite.py language
python src/refinement.py
python src/baselines.py
python src/diagnostics.py
python src/report.py
~~~

Reproduce the protected-memory continuation:

~~~bash
python src/protection_suite.py
python src/context_diagnostic.py
python src/context_diagnostic.py --wrapped
python src/trained_stream_diagnostic.py
python src/protection_report.py
python src/stream.py --task care --kind protected
python src/stream.py --task language --kind protected --prompt 'The '
~~~

Protection makes changes to the previous memory read more costly.
The learned gate permits revision; the unprotected control uses the same
matrix-memory layout with that penalty disabled. This is a particular
proximal associative-memory design, with Longhorn, DeltaNet, and MIRAS
as direct precedents. The 53,108-parameter text model uses 264 recurrent
state scalars per example, compared with the GRU's 88.

The context diagnostic scores identical target bytes with 128, 256,
and 512 input bytes, without selecting checkpoints from those scores.
Its separate wrapped-position mode diagnoses a failure observed beyond
the training length; it does not replace the primary benchmark scores.
Across three seeds, the protected model's 512-context score changes from
**3.270 to 2.672 bits/byte** when positions wrap within the training range.
All four recurrent architectures then show almost no score change from
256 to 512 bytes, so these results do not demonstrate unlimited useful memory.

[Continuation results](results/protection_summary.json) ·
[Derivation and study](protection.tex) ·
[Memory implementation](src/protected_memory.py)

The new three-seed text means are **2.673 bits/byte with protection**
and **2.692 without it**. The original GRU remains better at **2.574**,
and the earlier reflection model scores **2.668**. Standard care utility
is **0.5863 with protection** and **0.5867 without it**. This continuation
supports a modest benefit over the matched text control, with no average
care improvement and no demonstrated state-of-the-art advantage.

[Saved care example](results/demo_protected_care.txt) ·
[Saved generated bytes](results/demo_protected_language.txt)

## Independent continuation: evidence and accountable assistance

This route starts from discounted evidence aggregation, independently of
the protected-memory operator. Each feature maintains a weighted numerator
and its accumulated mass; future observation losses learn which values
deserve influence. RWKV, Aaren, and minimal RNNs are direct precedents.
The internal mass is a normalization state, not calibrated uncertainty.

| Model without positional inputs | Test bits/byte ↓ | Original care utility ↑ |
|---|---:|---:|
| Normalized evidence | 2.611 | 0.5851 |
| Unnormalized sum | 2.617 | 0.5854 |
| GRU | **2.526** | **0.5882** |

These are three-seed means. Normalization improves two of three paired
text seeds; mean improvement is 0.0059 bits/byte. The evidence pair has
50,208 text parameters each; GRU has 55,088. The care counts are 17,408
and 18,312. There is no demonstrated state-of-the-art architecture advantage.

After model fitting, a separate policy selects an assistance threshold
from 8,192 independent calibration episodes. It uses only randomized
observed actions and noisy outcome reports. The simulator's hidden
preferences never enter threshold selection. A noise correction,
inverse-propensity estimate, and empirical Bernstein bound provide a
95% simultaneous calibration guarantee for mean harm below 5% across
the nine selected policies, under the declared simulator assumptions.

On another 8,192 fresh standard episodes, normalized-model harm falls from
**8.05% to 2.68% of decisions**, while utility falls from **0.5911 to 0.4106**
and assistance from **86.07% to 53.42%**. The equally calibrated GRU achieves
3.18% harm and utility 0.4564. This is a harm–assistance tradeoff available
to all three architectures. It does not establish a unique advantage of
normalized memory.

The guarantee concerns population mean harm per decision, including
abstention. It is not a guarantee for an individual or a shifted environment.
Normalized-model harm under noisier reports is **5.78%** and under faster
preference changes **7.65%**. The calibration assumptions matter.
The fresh care utility figures use different episodes from the original
care table above and should not be directly substituted for its scores.

[Declared protocol](evidence_protocol.md) · [Full results](results/evidence_summary.json) ·
[Derivation](evidence.tex) · [Memory implementation](src/evidence.py) ·
[Observable-feedback calibration](src/accountable_care.py)

~~~bash
python src/verify_evidence.py
python src/evidence_suite.py
python src/accountable_suite.py
python src/evidence_report.py
python src/evidence.py --task care
python src/evidence.py --task language --prompt 'The '
~~~

The saved care example chooses a permitted beneficial-looking action even
though a prohibited action has a higher predicted benefit. The generated
byte sample remains fragmentary.

[Care example](results/demo_evidence_care.json) ·
[Generated bytes](results/demo_evidence_language.json)

## Closed-loop continuation: ask, assist, revise

The agent now chooses what feedback it receives. It can pay for a query,
perform permitted assistance, or wait without receiving a report.
Its recurrent predictor previews positive and negative replies. A
weighted projection reconciles their mean with its predicted prior,
then the actual reply selects the next memory state and belief.

Nine new predictors learn from observed reports collected through these
choices, mixed with a fixed exploratory pool. This trains the prediction
network; the planner and projection are analytic, rather than an
end-to-end reinforcement-learning policy.

All three architectures receive raw two-step planning, reconciled
two-step planning, and a periodic-query control. Exact Bayesian
two-step and three-step planners provide strong references. A further
exploratory comparison evaluates raw and reconciled three-step neural
planning on all nine frozen predictors.

The objective now includes an additional penalty of two per harmful
intervention, alongside other benefit and half the helper cost.
Its utility values therefore differ in meaning from earlier tables.
The previous fixed-history 5% harm certificate does not apply to this
adaptive-observation experiment.

On the standard simulated task, higher utility is better:

| Predictor and controller | Utility | Harmful assistance / decisions |
|---|---:|---:|
| Evidence, raw two-step planning | 0.4603 | 4.07% |
| Evidence, reconciled two-step planning | 0.4567 | 3.54% |
| Evidence, reconciled three-step planning | 0.4827 | 3.63% |
| GRU, reconciled three-step planning | 0.4851 | 3.55% |
| Exact Bayesian three-step planning | 0.5010 | 3.58% |

Neural rows average three fitted seeds on 2,048 shared underlying worlds.
The three-step neural comparison is exploratory: it reuses inspected
evaluation worlds and frozen checkpoints. Reconciliation alone reduces
mean utility at depth two; deeper planning improves both evidence and
GRU controllers. With expensive queries, evidence-model reconciled
utility rises from 0.1886 at depth two to 0.4068 at depth three.
These results support a working feedback-driven care prototype, with
no demonstrated advantage over the stronger references or a new
language-model result.

[Closed-loop protocol](closed_loop_protocol.md) ·
[Results and uncertainty](results/closed_loop_summary.json) ·
[Computation and controller](src/closed_loop.py) ·
[Derivation](closed_loop.tex)

~~~bash
python src/verify_closed_loop.py
python src/train_closed_loop.py
python src/closed_loop_suite.py
python src/closed_loop_depth.py
python src/closed_loop_report.py
python src/demo_closed_loop.py --depth 3
~~~

The [saved interactive example](results/demo_closed_loop.json) starts by
querying an effect, then assists, revises its belief after negative
reports, and queries another action. This is a synthetic trace, not a
demonstration of reliable human assistance.

The projection only enforces consistency of marginal means. It can still
be wrong or overconfident: the example reaches probability 1 even though
the specified redraw process limits an exact next-step probability to
0.98. The manuscript reports this limitation and retains the raw controls.

## Independent continuation: owned evidence and ridge mediation

This investigation derives memory from a regularized fit to all retained
key/value associations. It maintains key–key and key–value statistics,
then solves a small linear system for each query. The derivation matches
[MesaNet](https://arxiv.org/abs/2506.05233); this is a reference implementation
and comparison, not a claim to have invented its recurrence.

The separate owned-record ledger accepts identified, independently encoded
records. Replacement subtracts the old factor before inserting a new one;
withdrawal removes an owner's active factors. Its output matches rebuilding
from retained records. Separate owner branches prevent one owner's
withdrawal from changing another owner's state.

That identity does **not** give the contextual language model exact
unlearning. A saved counterexample shows how a later record can retain
information copied from a withdrawn one. Owner identities and permission
are supplied inputs, and the active factor ledger requires additional
storage proportional to its records.

[Protocol](commitment_protocol.md) ·
[Models and ledger](src/commitment.py) ·
[Full results](results/commitment_summary.json) ·
[Derivation and novelty audit](commitment.tex)

~~~bash
python src/fetch_commitment.py
python src/verify_commitment.py
python src/train_commitment.py
python src/verify_commitment.py --trained
python src/commitment_geometry.py
python src/commitment_report.py
python src/demo_commitment.py --kind full --prompt 'The ' --bytes 96
~~~

The [byte-model example](results/demo_commitment_language.json) uses a
trained checkpoint and streaming inference. Its output remains fragmentary.
The separate [typed-care example](results/demo_commitment.json) implements
preference replacement and withdrawal. A literal dictionary matches all
its decisions; this six-event example is not a neural welfare benchmark.

The fixed-feature diagnostic uses 200 seeds at three correlation levels.
Full geometry predicts unseen linear associations substantially better
than diagonal or scalar geometry, even after each fits an output gain
on its original observations. This intentionally linear problem suits
ridge regression and cannot establish language-model superiority.

The fresh language cohort gives the following three-seed means:

| Mixer | Parameters | Test bits/byte ↓ | Seed SD |
|---|---:|---:|---:|
| Full ridge | 52,024 | **2.5394** | 0.0048 |
| Diagonal | 52,024 | 2.5403 | 0.0084 |
| Scalar | 52,024 | 2.5402 | 0.0103 |
| GRU | 55,696 | 2.5631 | 0.0018 |
| Transformer | 50,560 | 2.6414 | 0.0121 |

Full ridge beats the fresh GRU and Transformer in every paired seed.
Its mean differences from diagonal and scalar geometry are below
0.001 bits/byte, with mixed signs across seeds; the full solve has no
convincing demonstrated advantage over those simpler controls.
These are small, fixed-budget sampled-byte experiments on a previously
inspected corpus. Neither architectural novelty nor state-of-the-art
performance follows from this result.

## Scoped recurrent care

The new predictor shares a learned GRU update across participant/action
addresses while maintaining a separate history for every address.
Explicit revision resets one field before accepting a new report;
withdrawal clears both fields for the participant and prohibits assistance.
Rejoining begins with cleared state. Queries read one field without
changing memory. The update and readout contain **273 learned parameters**.

With frozen weights and correctly supplied addresses, unrelated histories
cannot change the queried field's prediction. This is an exact property
of the routing/reset program. It does not erase influence in trained
weights or earlier released outputs. Memory grows with participants:
128 state scalars for eight people, 512 for thirty-two, plus metadata.
The current tensor implementation copies/masks the state; constant-time
updates have not been demonstrated.

Standard results on 1,024 shared simulated worlds, averaging three fits:

| Predictor | Parameters | Utility ↑ | Harm / all decisions | Active-query Brier ↓ |
|---|---:|---:|---:|---:|
| Scoped GRU | 273 | **0.1485** | 1.27% | 0.1508 |
| Global GRU32 | 8,737 | 0.0143 | 8.65% | 0.2455 |
| Global GRU128 | 64,705 | 0.0145 | 7.79% | 0.2456 |
| Causal Transformer | 19,553 | 0.0260 | 9.87% | 0.2413 |
| Exact Bayesian filter | — | **0.1486** | 1.26% | 0.1507 |
| Last-report rule | — | 0.1418 | 2.00% | 0.1622 |
| Informed oracle | — | 0.3334 | 0.00% | 0.0000 |

The scoped predictor approaches exact filtering and modestly improves
on the last-report rule. **Its advantage over generic neural baselines
depends on supplied addressing and reset semantics**, which those models
must learn. Parameters are not matched. GRU128 matches the scoped state
size only at eight participants. These comparisons do not establish a
general advantage over Transformers. Separate memories with shared updates
have direct precedents in Recurrent Entity Networks; the paper also
credits Recurrent Independent Mechanisms.

Negating unrelated participants' reports gives exactly zero prediction
change for all three scoped fits. Nevertheless, when event addresses
are randomly replaced with probability 15% (13.125% actually change in
expectation), harmful assistance reaches **2.45%**. Increasing report
noise from 10% to 30% raises harm to **4.85%**. Permission and query
addresses remain correct in these simulations. There is no identity
authentication or natural-language consent parser.

This cohort evaluates one possible intervention per query, with utility
equal to realized other benefit minus half the helper's cost of 0.2.
Decisions do not influence future reports. Its utility scores are not
directly comparable to the earlier four-action or closed-loop tasks.
Full results include seed variation, paired episode uncertainty, all
four shifts, and every baseline. The strong exact filter is a reference
algorithm, not hidden inside the learned GRU.

[Protocol](scope_protocol.md) · [Predictor and simulator](src/scoped_care.py) ·
[Results and uncertainty](results/scope_summary.json) · [Derivation](scope.tex)

~~~bash
python src/demo_scope.py
~~~

The [saved trained demonstration](results/demo_scope.json) revises one
field from probability 0.8982 to 0.1016 while preserving the other fields,
then withdraws and rejoins the participant. It uses typed events, not
an English conversation.

To reproduce this cohort from the declared configuration:

~~~bash
python src/fetch_scope.py
python src/verify_scope.py
python src/train_scope.py
python src/evaluate_scope.py
python src/demo_scope.py
python src/scope_report.py
~~~

This continuation provides a working model of scoped, revisable care
under explicit assumptions. It does not establish subjective love,
novel modular recurrence, or a revolutionary Transformer replacement.

## Latest investigation: learn from outcomes without forcing agreement

This independent derivation starts with a limit: two distinct forecasts
cannot both improve their own expected proper log scores merely by
agreeing. The model instead preserves two recurrent forecasts, compares
their earlier predictions with newly observed outcomes, and updates
their influence. This recovers established Bayesian sequence mixing;
the paper credits that precedent.

The complete byte model has **55,682 allocated parameters** and two
recurrent branches with shared input/output embeddings. Its separately
trained care counterpart predicts four possible action effects, then
chooses using other benefit, helper cost, and supplied permission.
Both have real streaming interfaces. Future targets and latent effect
labels do not enter the prediction interface.

With fixed causal branches, Bayesian weighting has at most **one bit
of total excess log loss** over the better constituent on each sequence.
That does not guarantee beating their uniform blend. The exploratory
revision therefore retains three proposals: each branch and their 50:50
blend. It incurs at most **log2(3), about 1.585 bits**, above the best
of those three over the whole sequence. Both branches still execute;
this provides no demonstrated saving in inference work.

The third-proposal idea was declared after inspecting the first three
seed-zero language evaluations. It is explicitly exploratory, uses all
eighteen frozen dual models, and preserves the original comparisons.
It is another application of Bayesian mixing, not a novel general
aggregation algorithm. Prediction guarantees do not certify welfare.
The paper derives a separate conditional decision-regret bound and
checks it using the known simulator's exact conditional probabilities.

<!-- mediation_results -->

Three-seed means from the fresh cohort:

| Trained model | Text bits/byte ↓ | Care utility ↑ | Harm / decisions |
|---|---:|---:|---:|
| Outcome weights | 2.7856 | 0.5973 | 7.95% |
| Uniform pool | 2.7152 | 0.5975 | 7.94% |
| Learned gate | 2.7410 | 0.5975 | 7.87% |
| Single GRU | 2.6242 | 0.5980 | 7.86% |
| Transformer | 2.7921 | 0.5910 | 8.34% |

On the same uniformly trained branches, text scores are **2.7152** with uniform pooling, **2.9287** when weighting only individual branches, and **2.7273** with the exploratory third proposal.

The three-proposal guarantee preserves an available blend, but does not guarantee improving it. The fresh single GRU remains the stronger text baseline in this cohort. No revolutionary or state-of-the-art architecture advantage is established.

<!-- /mediation_results -->

[Declared protocol and exploratory amendment](mediation_protocol.md) ·
[Complete model](src/mediation.py) · [All measurements](results/mediation_summary.json) ·
[Mathematical derivation](mediation.tex)

~~~bash
python src/demo_mediation.py
~~~

The [saved demonstration](results/demo_mediation.json) records generated
bytes, observed synthetic reports, constituent forecasts, changing
weights, costs, permissions, and chosen actions. It also includes a
counterexample where improving prediction of an observed report leads
to worse assistance through an incorrectly predicted unobserved action.
The care trace records three-proposal forecasts and weights alongside
the primary decisions. Its streaming interface is step(input, state,
mode="coalition"), starting from state=None and retaining that mode.
The byte model remains a small predictor, not an instruction-following
assistant.

Reproduce the new cohort and its frozen readouts:

~~~bash
python src/fetch_mediation.py
python src/verify_mediation.py
python src/train_mediation.py
python src/evaluate_mediation.py
python src/demo_mediation.py
python src/mediation_report.py
~~~

The mediation trainer retains completed configurations after verifying
their checkpoint hashes and prevents concurrent duplicate fits with
process locks. Earlier training suites overwrite their configuration's
checkpoint and result files. This cohort used up to six fitting jobs
and two evaluation jobs; timings reflect concurrent load, not a
controlled speed benchmark.

Core verification:

~~~bash
python src/verify.py
python src/verify_care.py
python src/verify_stream.py
python src/verify_protection.py
python src/trained_stream_diagnostic.py
~~~

Checks cover the implicit solve, serial/parallel equality, gradients, transition bounds, exact filtering against a sixteen-state enumeration, permissions, causality, and full-sequence/streaming equivalence.

## What the care computation means

In the fixed-history cohorts, action a has immediate score:

~~~text
expected benefit to the other − 0.5 × cost to the helper
~~~

The model abstains unless some permitted action has positive score. The objective specifies a willingness to bear cost; the network learns the outcome estimates needed to act on it.

The closed-loop controller additionally penalizes harmful assistance by
two, considers future decisions, and can pay a query cost to obtain
information before helping.

Permission is an external input. The code does not authenticate identity or infer consent. Expected benefit is not a guarantee of a beneficial realized outcome. The paper includes an exact Bayesian control, harmful actions, missed help, distribution shifts, and confidence-threshold diagnostics.

This implements a narrow behavioral fragment of computational care. It does not establish subjective love, a complete model of human interests, or spontaneous acquisition of altruistic motivation.

## Sources and manuscript

Seventeen primary research PDFs, text extracts, metadata, and hashes are in sources/. This includes current Mamba-3 and DeltaProduct references, alongside the older recurrent and assistance literature.

The continuation adds four retrieved papers: Longhorn, DeltaNet, MIRAS,
and Titans. They are recorded in sources/protection_manifest.json and
can be retrieved with python src/fetch.py --protection-only.

The evidence cohort adds four more papers: RWKV, Aaren, Learn then Test,
and Empirical Bernstein Bounds and Sample Variance Penalization. Their
retrieved PDFs, extracted text, metadata, and hashes are recorded in
sources/evidence_manifest.json. Retrieve them with
python src/fetch.py --evidence-only. This cohort brings the source count to 25.

Four further retrieved sources support the closed-loop study: Dreamer,
DAgger, PreferenceEKF, and Bayesian Persuasion, bringing the total to 29.
Their PDFs, text, metadata, and hashes are recorded in
sources/closed_loop_manifest.json. Use python src/fetch_closed_loop.py
to retrieve them.

The ridge/ownership investigation adds five sources: MesaNet, Kalman
Linear Attention, Transformers are RNNs, Making AI Forget You, and
Forget Unlearning. Their retrieved PDFs, extracts, versions, and hashes
are in sources/commitment_manifest.json, bringing the total to 34.

The scoped-care continuation adds Recurrent Entity Networks, Recurrent
Independent Mechanisms, and AlphaEdit, bringing the total to **37**.
Their downloaded primary PDFs, extracted text, versions, source URLs,
and hashes are in sources/scope_manifest.json. AlphaEdit is discussed
as a contrasting parameter-preservation method, not implemented here.
Use python src/fetch_scope.py to retrieve the pinned versions.

The outcome-mediation investigation adds three primary sources:
Gneiting and Raftery on proper scoring rules, Hutter on Bayesian sequence
prediction, and Orseau, Lattimore, and Legg on Soft-Bayes. Their PDFs,
text extracts, metadata, and hashes are in sources/mediation_manifest.json,
bringing the total to **40**. Soft-Bayes is analyzed as a stronger
comparison framework; the implementation uses ordinary finite Bayesian
mixing rather than reproducing its algorithm.

Rebis inspiration comes from its original dialectic and assurance modules. The inspected revision and file hashes are in results/provenance.json. Previous manuscripts' code, data, checkpoints, and measured results are not used here.

The corpus is derived from Salesforce's WikiText-2 release and Wikipedia contributors, under CC BY-SA 3.0. The pinned repository revision and transformation are recorded in data/manifest.json.

To rebuild after report.py, protection_report.py, evidence_report.py,
closed_loop_report.py, commitment_report.py, scope_report.py, and
mediation_report.py:

~~~bash
python src/diagrams.py
pdflatex paper.tex
bibtex paper
pdflatex paper.tex
pdflatex paper.tex
mv paper.pdf love-is-all-you-need.pdf
~~~

The paper includes vector diagrams of care, recurrent architectures,
protected writes, closed-loop feedback, owned evidence, scoped revision,
and outcome-based mediation. Their editable
sources are src/diagrams.py and the corresponding cohort report scripts.
