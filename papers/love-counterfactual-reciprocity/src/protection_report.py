"""Report all twelve continuation runs, separately from the original cohort."""
import hashlib, html, json, pathlib, statistics
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from torch.nn import functional as F
from model import Model
from care import episodes
from train import bytes_data

ROOT = pathlib.Path(__file__).resolve().parents[1]
KINDS = ["protected", "unprotected"]
NAMES = dict(protected="Protected memory", unprotected="Unprotected memory",
             reflection="Reflection", gru="GRU", transformer="Transformer")
CONDITIONS = ["standard", "long", "fast_change", "noisy", "stable"]
mean = statistics.mean
sd = statistics.stdev


def output(name, lines):
    (ROOT/"results"/name).write_text("\n".join(lines)+"\n")


def care_mean(run, condition, metric, key="evaluation"):
    return mean(r[metric] for r in run[key] if r["condition"] == condition)


def load_runs(task):
    steps = 1800 if task == "language" else 1200
    rows = [json.loads(p.read_text()) for p in (ROOT/"results").glob(f"{task}_*_n{steps}.json")]
    groups = {k: sorted((r for r in rows if r["args"]["kind"] == k),
                        key=lambda r:r["args"]["seed"])
              for k in KINDS+["reflection", "gru", "transformer"]}
    assert all([r["args"]["seed"] for r in rows] == [0, 1, 2] for rows in groups.values())
    return groups


@torch.no_grad()
def gate_diagnostic(run):
    saved = torch.load(ROOT/"checkpoints"/(run["tag"]+".pt"), weights_only=False)
    model = Model(**saved["config"]); model.load_state_dict(saved["model"]); model.eval()
    task = run["args"]["task"]
    if task == "care":
        x = episodes(900001, 32, 64)["x"]
    else:
        data = bytes_data("validation")
        starts = torch.linspace(0, len(data)-129, 16).long()
        x = data[starts[:, None]+torch.arange(128)]
    rows = []
    def record(module, inputs, value):
        c = module.in_features; heads = c//2
        q, k, _, _ = value[..., :4*c].chunk(4, -1)
        q = F.normalize(q.reshape(*q.shape[:-1], heads, 2), dim=-1, eps=1e-6)
        k = F.normalize(k.reshape(*k.shape[:-1], heads, 2), dim=-1, eps=1e-6)
        retention, strength, protection = value[..., 4*c:].chunk(3, -1)
        g = .95*protection[:, 1:].sigmoid(); strength = F.softplus(strength[:, 1:])
        d2 = (q[:, :-1]*k[:, 1:]).sum(-1).square()
        ratio = (1-g)*(1+strength)/(1+strength*(1-g*d2))
        rows.append(dict(retention=retention.sigmoid().mean().item(),
                         protection=g.mean().item(), alignment_squared=d2.mean().item(),
                         conditional_interference_ratio=ratio.mean().item()))
    hooks = [b.mix.project.register_forward_hook(record) for b in model.blocks]
    model(x)
    for hook in hooks: hook.remove()
    return dict(task=task, seed=run["args"]["seed"],
                **{key:mean(row[key] for row in rows) for key in rows[0]})


def geometry():
    # A single write with fixed unit residual and kappa=1, independent of learned scores.
    d = np.linspace(0, 1, 101)
    fig, axs = plt.subplots(1, 2, figsize=(8.4, 3.35))
    points = []
    for gamma in [0., .5, .95, 1.]:
        interference = (1-gamma)*d/(2-gamma*d*d)
        remaining_error = 1/(2-gamma*d*d)
        axs[0].plot(d, interference, label=f"protection {gamma:g}")
        axs[1].plot(d, remaining_error, label=f"protection {gamma:g}")
        points.extend(dict(alignment=float(x), protection=gamma,
                           interference=float(y), residual=float(z))
                      for x, y, z in zip(d, interference, remaining_error))
    axs[0].set(xlabel="Key/query alignment", ylabel="Change to prior read")
    axs[1].set(xlabel="Key/query alignment", ylabel="Remaining error on\nnew association")
    for ax in axs: ax.grid(alpha=.2)
    axs[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(ROOT/"figures/protection_tradeoff.pdf"); plt.close(fig)
    return points


def main():
    torch.set_num_threads(1)
    groups = {task:load_runs(task) for task in ["language", "care"]}
    language, care, ablation = [], [], []
    for kind in KINDS+["reflection", "gru", "transformer"]:
        rows = groups["language"][kind]
        language.append(dict(kind=kind, parameters=rows[0]["parameters"],
            effective_parameters=rows[0]["used_parameters"],
            validation=mean(r["validation"] for r in rows),
            test_bpb=mean(r["test_bpb"] for r in rows),
            test_sd=sd(r["test_bpb"] for r in rows)))
        for condition in CONDITIONS:
            rows = groups["care"][kind]
            record = dict(kind=kind, condition=condition, parameters=rows[0]["parameters"],
                          effective_parameters=rows[0]["used_parameters"])
            for metric in ["utility", "benefit", "self_cost", "harmful_rate", "help_rate",
                           "harmful_among_help", "missed_help", "brier", "permission_violations"]:
                values = [care_mean(r, condition, metric) for r in rows]
                record[metric] = mean(values); record[metric+"_sd"] = sd(values)
            care.append(record)
    for task in ["language", "care"]:
        rows = groups[task]["protected"]
        values = ([r["protection_disabled_validation_bpb"]-r["validation"] for r in rows]
                  if task == "language" else
                  [care_mean(r, "standard", "utility", "disabled_protection_evaluation")
                   -care_mean(r, "standard", "utility") for r in rows])
        ablation.append(dict(task=task, change=mean(values), sd=sd(values), per_seed=values))
    gates = [gate_diagnostic(run) for task in ["language", "care"] for run in groups[task]["protected"]]
    geometry_rows = geometry()
    l = {r["kind"]:r for r in language}
    c = {(r["kind"],r["condition"]):r for r in care}
    paired = dict(
        text=[a["test_bpb"]-b["test_bpb"] for a,b in zip(groups["language"]["protected"],groups["language"]["unprotected"])],
        care=[care_mean(a,"standard","utility")-care_mean(b,"standard","utility")
              for a,b in zip(groups["care"]["protected"],groups["care"]["unprotected"])])
    context_runs=[json.loads(p.read_text()) for p in (ROOT/"results").glob("context_language_*.json")]
    context=[]
    for kind in ["protected","unprotected","reflection","gru"]:
        rows=sorted((r for r in context_runs if r["kind"]==kind),key=lambda r:r["seed"])
        assert [r["seed"] for r in rows]==[0,1,2]
        for length in [128,256,512]:
            values=[next(x["bpb"] for x in r["rows"] if x["context"]==length) for r in rows]
            context.append(dict(kind=kind,length=length,bpb=mean(values),sd=sd(values)))
    ct={(r["kind"],r["length"]):r for r in context}
    output("protection_context.tex",[
        NAMES[k]+" & "+" & ".join(f"{ct[k,n]['bpb']:.3f} $\\pm$ {ct[k,n]['sd']:.3f}" for n in [128,256,512])+r" \\"
        for k in ["protected","unprotected","reflection","gru"]])
    output("protection_context_interpretation.tex",[
        f"At identical target positions, extending context from 128 to 512 changes protected-memory error by {ct['protected',512]['bpb']-ct['protected',128]['bpb']:+.4f} BPB and GRU error by {ct['gru',512]['bpb']-ct['gru',128]['bpb']:+.4f} BPB. Their mean 512-context scores are {ct['protected',512]['bpb']:.4f} and {ct['gru',512]['bpb']:.4f}, respectively. Context and sinusoidal position range both change in this diagnostic."])
    wrapped_runs=[json.loads(p.read_text()) for p in (ROOT/"results").glob("context_wrapped_language_*.json")]
    wrapped=[]
    for kind in ["protected","unprotected","reflection","gru"]:
        rows=sorted((r for r in wrapped_runs if r["kind"]==kind),key=lambda r:r["seed"])
        assert [r["seed"] for r in rows]==[0,1,2]
        for length in [128,256,512]:
            values=[next(x["bpb"] for x in r["rows"] if x["context"]==length) for r in rows]
            wrapped.append(dict(kind=kind,length=length,bpb=mean(values),sd=sd(values)))
    wt={(r["kind"],r["length"]):r for r in wrapped}
    output("protection_wrapped.tex",[
        NAMES[k]+" & "+" & ".join(f"{wt[k,n]['bpb']:.3f} $\\pm$ {wt[k,n]['sd']:.3f}" for n in [256,512])
        +f" & {wt[k,512]['bpb']-ct[k,512]['bpb']:+.3f}"+r" \\"
        for k in ["protected","unprotected","reflection","gru"]])
    output("protection_wrapped_interpretation.tex",[
        f"At context 512, wrapping positions changes protected-memory error by {wt['protected',512]['bpb']-ct['protected',512]['bpb']:+.4f} BPB and GRU error by {wt['gru',512]['bpb']-ct['gru',512]['bpb']:+.4f} BPB. With wrapping, their scores are {wt['protected',512]['bpb']:.4f} and {wt['gru',512]['bpb']:.4f}. All learned parameters and target positions remain fixed.",
        f"Across the four architectures, the largest absolute change in wrapped mean BPB between contexts 256 and 512 is {max(abs(wt[k,512]['bpb']-wt[k,256]['bpb']) for k in ['protected','unprotected','reflection','gru']):.3g}. These scores plateau despite the longer available history; they do not demonstrate useful retention of arbitrarily distant information."])
    summary = dict(new_runs=12, total_runs=42, language=language, care=care,
                   paired_differences=paired, ablations=ablation, gates=gates,
                   geometry=geometry_rows, context=context, wrapped_context=wrapped)
    (ROOT/"results/protection_summary.json").write_text(json.dumps(summary,indent=2))
    output("protection_language.tex",[
        f"{NAMES[r['kind']]} & {r['parameters']:,} & {r['effective_parameters']:,} & {r['validation']:.3f} & {r['test_bpb']:.3f} $\\pm$ {r['test_sd']:.3f} \\\\"
        for r in language])
    output("protection_care.tex",[
        f"{NAMES[k]} & {c[k,'standard']['utility']:.4f} $\\pm$ {c[k,'standard']['utility_sd']:.4f} & {100*c[k,'standard']['harmful_rate']:.2f} & {c[k,'long']['utility']:.4f} & {c[k,'noisy']['utility']:.4f} \\\\"
        for k in NAMES])
    output("protection_runs.tex",[
        f"{task.title()} & {kind.title()} & {r['args']['seed']} & {r['best_step']} & {r['validation']:.4f} & "
        +(f"{r['test_bpb']:.4f}" if task=="language" else f"{care_mean(r,'standard','utility'):.4f}")+r" \\"
        for task in ["language","care"] for kind in KINDS for r in groups[task][kind]])
    output("protection_macros.tex",[
        r"\newcommand{\ProtectedBPB}{"+f"{l['protected']['test_bpb']:.3f}"+"}",
        r"\newcommand{\UnprotectedBPB}{"+f"{l['unprotected']['test_bpb']:.3f}"+"}",
        r"\newcommand{\ProtectedUtility}{"+f"{c['protected','standard']['utility']:.4f}"+"}"])
    text_wins=sum(v<0 for v in paired["text"])
    care_wins=sum(v>0 for v in paired["care"])
    output("protection_interpretation.tex",[
        f"Protected memory obtains {l['protected']['test_bpb']:.4f} mean test BPB, versus {l['unprotected']['test_bpb']:.4f} for its unprotected control and {l['gru']['test_bpb']:.4f} for GRU. Protection changes paired text error by {mean(paired['text']):+.4f} BPB, improving {text_wins} of three seeds.",
        f"Standard care utility is {c['protected','standard']['utility']:.4f} with protection and {c['unprotected','standard']['utility']:.4f} without it; protection improves {care_wins} of three seeds. Protected memory produces benefit {c['protected','standard']['benefit']:.4f}, incurs helper cost {c['protected','standard']['self_cost']:.4f}, and makes harmful interventions on {100*c['protected','standard']['harmful_rate']:.2f}\\% of all decisions.",
        f"Disabling protection after training changes validation error by {ablation[0]['change']:+.4f} BPB and standard care utility by {ablation[1]['change']:+.4f}. These are disabled-minus-enabled changes, distinct from training the control from initialization.",
        "A conditional preservation theorem does not establish an empirical advantage. The independently trained control, the GRU comparison, enlarged state, and reuse of the previously inspected evaluation corpus all limit architectural claims."])
    output("protection_gates.tex",[
        f"On fixed validation inputs, mean protection is {mean(r['protection'] for r in gates if r['task']=='language'):.3f} for language and {mean(r['protection'] for r in gates if r['task']=='care'):.3f} for care. The corresponding mean conditional interference ratios are {mean(r['conditional_interference_ratio'] for r in gates if r['task']=='language'):.3f} and {mean(r['conditional_interference_ratio'] for r in gates if r['task']=='care'):.3f}. Ratios compare one write with identical incoming state and features, not full trajectories after disabling protection."])
    precision=json.loads((ROOT/"results/protection_trained_stream.json").read_text())["rows"]
    output("protection_stream_interpretation.tex",[
        f"A separate 512-step input on the trained seed-zero checkpoint gives a float32 maximum logit difference of {precision[0]['max_logit_error']:.3g}, exceeding the initially chosen absolute threshold of 0.00002. Its mean score difference is only {precision[0]['bpb_difference']:.3g} BPB. In float64 the maximum logit difference falls to {precision[1]['max_logit_error']:.3g}, with score difference {precision[1]['bpb_difference']:.3g}. This supports a roundoff explanation for that discrepancy and cannot explain the much larger positional effect. The initial threshold exceedance is retained in the diagnostic artifact."])
    fig, ax=plt.subplots(figsize=(7,3.3))
    for kind in ["protected","unprotected","reflection","gru"]:
        runs=groups["language"][kind]
        scores=np.array([[p["validation"] for p in r["curve"]] for r in runs])
        steps=[p["step"] for p in runs[0]["curve"]]
        ax.plot(steps,scores.mean(0),label=NAMES[kind])
        ax.fill_between(steps,scores.mean(0)-scores.std(0,ddof=1),scores.mean(0)+scores.std(0,ddof=1),alpha=.12)
    ax.set(xlabel="Optimizer updates",ylabel="Validation bits per byte"); ax.grid(alpha=.2)
    ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(ROOT/"figures/protection_learning.pdf"); plt.close(fig)
    refs=[]
    for r in json.loads((ROOT/"sources/protection_manifest.json").read_text()):
        escape=lambda s:html.unescape(s).replace("&",r"\&")
        refs.append("@misc{"+r["key"]+",\n title={{"+escape(r["title"][0])+"}},\n author={"
                    +escape(" and ".join(r["authors"]))+"},\n year={"+r["date"][0][:4]+"},\n howpublished={arXiv:"
                    +r["arxiv"]+"v"+str(r["version"])+"},\n url={"+r["url"]+"}\n}")
    (ROOT/"protection_references.bib").write_text("\n\n".join(refs)+"\n")
    provenance={"source_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted((ROOT/"src").glob("*.py"))}}
    (ROOT/"results/protection_provenance.json").write_text(json.dumps(provenance,indent=2))
    print(json.dumps(dict(language=language,paired=paired,ablations=ablation,gates=gates),indent=2))


if __name__ == "__main__":
    main()
