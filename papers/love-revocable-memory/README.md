# Love Is All YOU Need

**Revocable Evidence and the Limits of Computational Care**

[Read the 17-page paper](paper.pdf). This independent research draft defines a narrow computational fragment of love: keeping another participant identifiable and allowing that participant to replace or withdraw the relation being maintained. It derives and implements a revocable ridge-regression ledger and trains complete attention-free byte language models.

The regression mechanism is established prior art, especially mesa-layers and MesaNet. This is not a demonstrated revolutionary or state-of-the-art architecture.

## Measured results

Fifteen complete models, three seeds per architecture, trained on a fresh, pinned Tiny Shakespeare corpus. Every run predicts 921,600 training bytes; checkpoints are selected on validation.

| Model | Parameters | Held-out bits/byte, mean ± sample SD |
|---|---:|---:|
| Full-prefix ridge | 56,080 | 2.915 ± 0.005 |
| Revocable-window ridge | 56,080 | 2.921 ± 0.020 |
| Gated-delta control | 56,464 | 2.851 ± 0.006 |
| GRU | 55,088 | 2.811 ± 0.003 |
| Small Transformer | 57,408 | 3.317 ± 0.030 |

Lower is better. The finite window improves only one paired seed and loses on average. Both recurrent controls beat full-prefix ridge in all three seeds. A later, validation-tuned byte n-gram diagnostic reaches **2.658 BPB**; it is not parameter matched.

In 160 paired relational simulations, near-capacity preference errors are **0.04% for the ledger**, **20.73% for tuned delta**, and **0% for exact keyed lookup**. Feature collisions and erroneous reports cause failures. These are synthetic preference errors, not observed human harm.

All numbers come from [raw summaries](results/summary.json), [per-episode relational results](results/relational.json), and the individual training JSON files in results/.

## Run the implementations

The experiments used Python 3.13.5, CPU PyTorch 2.14.0, NumPy 2.5.3, and Matplotlib 3.11.1. Existing session environment: /tmp/rebis-love-env/bin/python. A portable environment can install the dependencies below; exact historical versions are in requirements.txt.

~~~bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python src/ledger.py
python src/generate.py --kind ridge_window --prompt 'JULIET:'
~~~

The ledger demonstration sets a preference, replaces it, then withdraws it. The neural sampler loads the saved seed-zero checkpoint and recomputes the last 96 bytes per step. This is a complete trained next-byte model, not an optimized streaming decoder or an instruction-following assistant.

[A fixed-seed generated sample](results/sample.txt) contains word fragments and incoherent sentences. The models are small research prototypes.

~~~bash
python src/train.py --kind ridge_window --width 48 --seed 0 --steps 1200
python src/run_suite.py
OPENBLAS_NUM_THREADS=1 python src/relational.py
python src/ngram.py
python src/report.py
~~~

Training and evaluation commands overwrite results for the same configuration. The suite runs three CPU jobs concurrently. Reproduction timing depends on hardware and concurrent load. The main configuration was fixed before scores; the n-gram diagnostic was added after early neural results.

## Guarantees and their limits

- Replacing or withdrawing a fixed record gives the same sufficient statistics as rebuilding from the current active records.
- Exact recipient-specific deletion requires the stored contribution or equivalent information; aggregate Gram/cross matrices and a recipient ID are not enough.
- Active-set fitting minimizes aggregate squared error. It cannot ensure that every other prediction stays unchanged.
- Permission is an external, explicit input. The code does not authenticate identities or infer consent.
- Deleting a fixed contribution does not erase information copied into later neural features, learned weights, saved checkpoints, or previous outputs.
- The language models and recipient simulation share regression algebra. The language models were not trained to infer or respect human preferences.

Numerical checks:

~~~bash
python src/check_model.py
python src/check_ledger.py
~~~

The checks cover causality beyond the expiry horizon, gradients, parallel/sequential equivalence, atomic rejection, replacement, withdrawal, and an explicit indirect-information counterexample. Full ledger reconstruction is checked during every synthetic evaluation episode.

## Research and manuscript

Fourteen retrieved primary papers, including the June 2026 MesaNet revision, are in sources/. The manifest records titles, authors, source URLs, versions, and PDF hashes. The paper's research audit explains the role and limitation of each source.

Rebis inspiration comes from the original dialectic and assurance modules at commit f30cf6a04db06a27db7b9e3b095588b75f387589. No earlier paper's architecture, code, trained checkpoint, dataset, or experiment score is used in this study.

~~~bash
pdflatex paper.tex
bibtex paper
pdflatex paper.tex
pdflatex paper.tex
~~~

The title names a proposed operational interpretation of care. It does not establish a complete scientific theory of love or subjective feeling.
