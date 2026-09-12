# Love Is All YOU Need

An independent research artifact on Rebis-inspired relational inference and positive evidence recurrence.

Read [the paper](paper.pdf). It includes nineteen primary research papers, a pinned Rebis source analysis, mathematical derivations, the complete experimental protocols, and negative results. Retrieved PDFs are in source_papers/; their versions and hashes are in [sources.json](sources.json).

The implemented care policy learns another simulated agent's preferences, weighs the consequences of helping, asks when information is worth its cost, and respects supplied permission and resources. The continuation adds persistent beliefs about report meaning, binary feedback about actual offers, paid questions about whether an option would help, and explicit model revision. This is an operational fragment of care, not evidence of human emotions.

The complete recurrent byte model trains all 69,036 parameters from scratch. Its language states do **not** have demonstrated recipient or welfare semantics; the care and language experiments share update algebra but are separate systems.

## Results

Mean held-out bits per byte across three training seeds, lower is better:

| Model | Test BPB |
|---|---:|
| Positive evidence | 2.393 |
| Matched averaging control | 2.416 |
| GRU | 2.293 |
| Small Transformer with the shared convolution | 2.746 |

These are small Rebis-code experiments, not standard benchmark results. The evidence-versus-average paired 95% interval includes zero. The GRU is better in all three seeds.

In the matched simulator, clarification increases joint welfare from 0.349 to 0.394. Under misleading reports it reduces welfare from −0.484 to −0.553. A two-interpretation model improves the latter to −0.110, still worse than inaction. The paper reports all three scenarios and all eight policies.

The continuation tests repeated interaction with the same recipients. All comparison policies can use the new paid binary questions. These selected results count welfare over **all 40 interactions**, including early harmful decisions:

| Scenario | Fixed report model | Outcome feedback | Feedback and revision |
|---|---:|---:|---:|
| Matched reports | 0.398 | 0.395 | 0.393 |
| Relabeled reports | −0.486 | 0.272 | 0.253 |
| Reporting mechanism changes | −0.046 | −0.001 | 0.229 |
| Incorrectly modeled feedback noise | −0.513 | 0.026 | −0.026 |

The results use 20 cohort seeds with 128 recipients each. Complete comparisons, including the mixture without offer-outcome updates and a question-only baseline, are in [feedback_query_results.json](feedback_query_results.json). [The preceding condition](feedback_results.json) tests outcome feedback without the added binary questions. The extra channel supplies information and is part of the experimental assumption; its cost is included. This has not been validated on human relationships.

Three further language-model variants—log readout, increased initial retention, and their combination—lost to the original in a four-run validation pilot. Their weights and records are in refinement_runs/. They were not scored on test data or promoted as improved architectures.

**A revolutionary or state-of-the-art advantage has not been established.**

## Try repeated interaction

~~~python
import torch
from care import PreferenceFilter
from feedback_care import experiment

fitted = PreferenceFilter()
fitted.load_state_dict(
    torch.load("preference_filter.pt", weights_only=True)["state_dict"]
)
emissions, hazard = fitted.parameters_numpy()
results = experiment(
    seed=0, scenario="switch", learned=emissions, hazard=hazard,
    n=16, rounds=40, binary_queries=True
)
for result in results:
    print(result["method"], result["overall"]["welfare"])
~~~

The vectorized OutcomeCare class stores one recipient per batch row. A round starts with begin, consumes reports through observe, selects an action through recommend, conditions on an actually requested reply, and incorporates binary offer feedback through outcome before end. Action codes 6–9 denote binary questions about categories 0–3; the original codes 0–5 retain their meaning. A failed offer supplies a negative observation about that offer, not the hidden correct category. Permission remains an explicit separate input.

## Try the learned care computation

Run from this directory in an environment with NumPy and PyTorch:

~~~python
import torch
from care import PreferenceFilter, RelationalCare, ASK_COST

model = PreferenceFilter()
saved = torch.load("preference_filter.pt", weights_only=True)
model.load_state_dict(saved["state_dict"])
emissions, hazard = model.parameters_numpy()
agent = RelationalCare(emissions, hazard)

agent.set_permission("recipient", True)
print(agent.recommend("recipient", resource=0.5))
# action 5: ask; unknown preference, expected question value about 0.5997

print(agent.clarify("recipient", reply=2,
                    resource_after_question=0.5 - ASK_COST))
# action 3: offer the category whose zero-based index is 2
# posterior probability for that category is about 0.8990

agent.set_permission("recipient", False)
print(agent.recommend("recipient", resource=0.45))
# action 0: inaction
~~~

Action codes are 0 for inaction, 1–4 for offers, and 5 for clarification. Reports and response categories use zero-based indices 0–3. The application supplies permission and resources and pays the question cost before calling clarify. These methods recommend simulator actions; they do not perform external acts.

## Reproduce

The measured environment used Python 3.13.5, PyTorch 2.14.0+cpu, NumPy 2.5.3, SciPy 1.18.1, and Matplotlib 3.11.1. The full environment and verification measurements are in [audit_results.json](audit_results.json). No GPU, pretrained weights, or paid API is needed.

The corpus loader expects this directory inside the Rebis repository and verifies every source file against [corpus.json](corpus.json). Use the pinned source contents. The source corpus is split by whole files; repeated templates have not been semantically deduplicated.

~~~bash
python care.py
for method in product average gru transformer; do
  for seed in 0 1 2; do
    python train_sequence.py --method "$method" --seed "$seed" --steps 800
  done
done
python train_sequence.py --summary
python make_artifacts.py
python audit.py
python feedback_care.py
python feedback_care.py --binary-queries
for variant in product log persistent log_persistent; do
  python refine_sequence.py --variant "$variant" --seed 3 --phase pilot
done
python refine_sequence.py --select
python make_feedback_artifacts.py
python audit_feedback.py
~~~

Training overwrites the corresponding supplied checkpoints and records. Copy the artifact first if you want to retain the original measurements.

To load the complete evidence language model:

~~~python
import torch
from network import SequenceModel, sample

saved = torch.load("sequence_runs/product-0.pt", weights_only=True)
model = SequenceModel(saved["method"])
model.load_state_dict(saved["state_dict"])
model.eval()
print(sample(model))
~~~

Generated bytes are diagnostic samples, not validated or executed Rebis programs.

To build the manuscript with a standard LaTeX installation:

~~~bash
pdflatex paper.tex
bibtex paper
pdflatex paper.tex
pdflatex paper.tex
~~~

The assistance policies are exploratory implementations of specified models. Their parameters and design choices should not be treated as a validated account of human love. Primary-source PDFs retain their original authors' rights.
