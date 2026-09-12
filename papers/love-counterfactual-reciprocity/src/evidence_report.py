"""Generate complete cohort tables and vector figures from saved results."""
import hashlib
import html
import json
import pathlib
import statistics
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
KINDS = ['evidence', 'evidence_sum', 'evidence_gru']
NAMES = dict(evidence='Normalized evidence', evidence_sum='Unnormalized sum', evidence_gru='GRU, no positions')
COLORS = dict(evidence='#176b87', evidence_sum='#bb6633', evidence_gru='#555555')
mean, sd = statistics.mean, statistics.stdev


def write(name, content):
    (ROOT/'results'/name).write_text(content+'\n')


def primary(task, kind):
    width = (44 if task == 'language' else 28) if kind == 'evidence_gru' else (48 if task == 'language' else 32)
    steps = 1800 if task == 'language' else 1200
    rows = [json.loads((ROOT/'results'/f'{task}_{kind}_w{width}_s{s}_n{steps}.json').read_text()) for s in range(3)]
    for row in rows:
        path = ROOT/'checkpoints'/(row['tag']+'.pt')
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row['checkpoint_sha256']
    return rows


def care_score(row):
    return mean(r['utility'] for r in row['evaluation'] if r['condition'] == 'standard')


def model_diagram():
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.set(xlim=(0, 10), ylim=(0, 6)); ax.axis('off')
    def box(x, y, w, h, label, color='#e7f0f4'):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.08',facecolor=color,edgecolor='#345363',linewidth=1))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=9)
    def arrow(start, end):
        ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=12,color='#345363',linewidth=1.2))
    box(.1,4.3,1.6,1.1,'Observation\nhistory')
    box(2.2,4.95,2.1,.65,'Value proposal: v')
    box(2.2,3.9,2.1,.65,'Weight w, discount a')
    box(4.95,4.05,2.25,1.5,'Persistent memory\nN ← aN + (1−a)wv\nD ← aD + (1−a)w\nread N / D')
    box(7.85,4.3,1.95,1.1,'Next-outcome\nprediction p')
    arrow((1.7,4.95),(2.2,5.27)); arrow((1.7,4.65),(2.2,4.22))
    arrow((4.3,5.27),(4.95,5.1)); arrow((4.3,4.22),(4.95,4.45))
    arrow((7.2,4.85),(7.85,4.85))
    ax.text(5,3.35,'Prediction loss teaches evidential influence through time',ha='center',fontsize=10)
    ax.plot([.1,9.8],[3.02,3.02],color='#bbbbbb',linestyle='--')
    box(.1,.65,2.3,1.6,'Independent calibration\nRandomized action\n+ noisy report\n(no hidden labels)',color='#f6f0df')
    box(3.25,.65,2.8,1.6,'Correct observed harm\nBound population risk\nSelect a threshold',color='#f6f0df')
    box(7.05,.65,2.7,1.6,'Permitted assistance\nif benefit exceeds cost\nand risk rule passes',color='#e7f1e8')
    arrow((2.4,1.45),(3.25,1.45)); arrow((6.05,1.45),(7.05,1.45))
    arrow((8.8,4.3),(8.8,2.25))
    ax.plot([8.8,4.65],[2.65,2.65],color='#345363',linewidth=1.2)
    arrow((4.65,2.65),(4.65,2.25))
    ax.text(6.4,2.72,'Fixed model predictions',fontsize=8,ha='center')
    ax.text(5,.1,'Hidden preferences enter evaluation only. Language and care have separate trained weights.',ha='center',fontsize=8)
    fig.tight_layout()
    fig.savefig(ROOT/'figures/evidence_architecture.pdf',bbox_inches='tight')
    plt.close(fig)


def main():
    groups = {task:{kind:primary(task,kind) for kind in KINDS} for task in ['language','care']}
    accountable = {kind:[json.loads((ROOT/'results'/f'accountable_{kind}_{seed}.json').read_text()) for seed in range(3)] for kind in KINDS}
    for kind in KINDS:
        for fit, record in zip(groups['care'][kind], accountable[kind]):
            assert fit['checkpoint_sha256'] == record['checkpoint_sha256']
            assert record['calibration']['upper_bound'][record['selected_index']] <= .05
    primary_rows, checkpoint_rows, summary = [], [], {}
    for kind in KINDS:
        language, care = groups['language'][kind], groups['care'][kind]
        bpb = [r['test_bpb'] for r in language]
        utility = [care_score(r) for r in care]
        summary[kind] = dict(text_mean=mean(bpb), text_sd=sd(bpb), care_mean=mean(utility),
                             care_sd=sd(utility), language_parameters=language[0]['parameters'],
                             care_parameters=care[0]['parameters'])
        primary_rows.append(f"{NAMES[kind]} & {language[0]['parameters']:,} & \\({mean(bpb):.3f}\\pm{sd(bpb):.3f}\\) & \\({mean(utility):.4f}\\pm{sd(utility):.4f}\\) \\\\")
        for task, runs in [('Text',language),('Care',care)]:
            for r in runs:
                evaluation = r['test_bpb'] if task == 'Text' else care_score(r)
                checkpoint_rows.append(f"{task} & {NAMES[kind]} & {r['args']['seed']} & {r['best_step']} & {r['validation']:.4f} & {evaluation:.4f} \\\\")
    write('evidence_primary.tex','\n'.join(primary_rows))
    write('evidence_runs.tex','\n'.join(checkpoint_rows))
    diffs = [a['test_bpb']-b['test_bpb'] for a,b in zip(groups['language']['evidence'],groups['language']['evidence_sum'])]
    summary['paired_text_normalized_minus_sum'] = diffs
    norm, raw, gru = [summary[k] for k in KINDS]
    direction = 'improves' if mean(diffs)<0 else 'worsens'
    wins = sum(d<0 for d in diffs)
    text = (
        f"Normalized evidence obtains {norm['text_mean']:.3f} text bits per byte, "
        f"compared with {raw['text_mean']:.3f} for the parameter-matched unnormalized sum "
        f"and {gru['text_mean']:.3f} for the new GRU control. Normalization {direction} "
        f"the mean score by {abs(mean(diffs)):.4f} BPB and improves {wins} of three paired seeds. "
        f"Standard care utility is {norm['care_mean']:.4f}, {raw['care_mean']:.4f}, and "
        f"{gru['care_mean']:.4f}, respectively. These comparisons test the normalization "
        "mechanism without borrowing the earlier protected-memory result. "
        "The fixed-budget cohort does not establish superiority over modern Transformers."
    )
    write('evidence_interpretation.tex',text)
    write('evidence_macros.tex',
          f"\\newcommand{{\\EvidenceBPB}}{{{norm['text_mean']:.3f}}}\n"
          f"\\newcommand{{\\EvidenceSumBPB}}{{{raw['text_mean']:.3f}}}\n"
          f"\\newcommand{{\\EvidenceGRUBPB}}{{{gru['text_mean']:.3f}}}")
    risk_rows, selection_rows, risk = [], [], {}
    for kind in KINDS:
        risk[kind] = {}
        for condition in ['standard','fast_change','noisy','stable','long']:
            rows = [next(e for e in r['evaluation'] if e['condition']==condition) for r in accountable[kind]]
            risk[kind][condition] = {
                policy:{metric:mean(r[policy][metric]['mean'] for r in rows)
                        for metric in ['harmful_rate','utility','help_rate','benefit','self_cost','permission_violations']}
                for policy in ['base','calibrated']}
            for policy in ['base','calibrated']:
                risk[kind][condition][policy]['harmful_among_help'] = mean(r[policy]['harmful_among_help'] for r in rows)
        r = risk[kind]['standard']
        risk_rows.append(f"{NAMES[kind]} & {100*r['base']['harmful_rate']:.2f} & {100*r['calibrated']['harmful_rate']:.2f} & {r['base']['utility']:.4f} & {r['calibrated']['utility']:.4f} \\\\")
        for record in accountable[kind]:
            i = record['selected_index']
            sel = record['calibration']
            selection_rows.append(f"{NAMES[kind]} & {record['seed']} & {record['selected_threshold']:.3f} & {100*sel['mean'][i]:.2f} & {100*sel['upper_bound'][i]:.2f} \\\\")
    write('accountable_primary.tex','\n'.join(risk_rows))
    write('accountable_selections.tex','\n'.join(selection_rows))
    standard = risk['evidence']['standard']
    r0, r1 = standard['base'], standard['calibrated']
    noisy = risk['evidence']['noisy']['calibrated']
    benefit_other = risk['evidence_gru']['standard']['calibrated']
    normalized_tests = [r['evaluation'][0]['calibrated']['harmful_rate'] for r in accountable['evidence']]
    harm_min, harm_max = min(r['mean'] for r in normalized_tests), max(r['mean'] for r in normalized_tests)
    se_min, se_max = min(r['se'] for r in normalized_tests), max(r['se'] for r in normalized_tests)
    write('accountable_interpretation.tex',
          f"For normalized evidence, mean harmful interventions fall from "
          f"{100*r0['harmful_rate']:.2f}\\% to {100*r1['harmful_rate']:.2f}\\% of decisions, "
          f"while utility changes from {r0['utility']:.4f} to {r1['utility']:.4f}. "
          f"The assistance rate falls from {100*r0['help_rate']:.2f}\\% to {100*r1['help_rate']:.2f}\\%; "
          f"harm among assisted decisions is {100*r1['harmful_among_help']:.2f}\\%. "
          f"Across the three fitted models, calibrated harm ranges from "
          f"{100*harm_min:.2f}\\% to {100*harm_max:.2f}\\%, with individual "
          f"episode-level standard errors between {100*se_min:.3f} and {100*se_max:.3f} "
          "percentage points. These errors describe evaluation sampling, not "
          "uncertainty across model families or environments. "
          "This is a risk--assistance tradeoff, not a free improvement in welfare. "
          f"The equally calibrated GRU attains {100*benefit_other['harmful_rate']:.2f}\\% harm "
          f"and utility {benefit_other['utility']:.4f}; therefore the wrapper must not be "
          "credited solely to the normalized architecture. "
          f"Under noisier reports, calibrated normalized-model harm is "
          f"{100*noisy['harmful_rate']:.2f}\\%, illustrating the importance of the calibration "
          "distribution. Per-episode standard errors, selected thresholds, all bounds, "
          "and all control results are retained in the JSON artifacts. "
          "The observable correction with noise 0.1 is biased in the noise-0.3 shift; "
          "its shifted values are diagnostics only, not a new certificate.")
    write('accountable_macros.tex',
          f"\\newcommand{{\\AccountableBaseHarm}}{{{100*r0['harmful_rate']:.2f}}}\n"
          f"\\newcommand{{\\AccountableHarm}}{{{100*r1['harmful_rate']:.2f}}}")
    shifts = []
    for c in ['fast_change','noisy','stable','long']:
        r = risk['evidence'][c]
        shifts.append(f"{c.replace('_',' ').title()} & {100*r['base']['harmful_rate']:.2f} & {100*r['calibrated']['harmful_rate']:.2f} & {r['calibrated']['utility']:.4f} \\\\")
    write('accountable_shifts.tex','\n'.join(shifts))
    summary['accountable_care'] = risk
    summary['calibration'] = dict(episodes=8192, models=9, thresholds=21, family_delta=.05, target=.05)
    summary['verification'] = json.loads((ROOT/'results/evidence_verification.json').read_text())
    write('evidence_summary.json',json.dumps(summary,indent=2))
    refs = json.loads((ROOT/'sources/evidence_manifest.json').read_text())
    entries = []
    for r in refs:
        assert hashlib.sha256((ROOT/'sources'/(r['key']+'.pdf')).read_bytes()).hexdigest()==r['sha256']
        authors = html.unescape(' and '.join(r['authors']))
        entries.append('@misc{'+r['key']+',\n  title={{'+html.unescape(r['title'][0])+'}},\n  author={'+authors+'},\n  year={'+r['date'][0][:4]+'},\n  howpublished={arXiv:'+r['arxiv']+'v'+str(r['version'])+'},\n  url={'+r['url']+'}\n}')
    (ROOT/'evidence_references.bib').write_text('\n\n'.join(entries)+'\n')
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    model_diagram()
    fig, ax = plt.subplots(figsize=(7.8,3.7))
    for kind in KINDS:
        curves = groups['language'][kind]
        values = np.array([[p['validation'] for p in r['curve']] for r in curves])
        steps = [p['step'] for p in curves[0]['curve']]
        ax.plot(steps, values.mean(0), label=NAMES[kind], color=COLORS[kind], marker='o',ms=3)
        ax.fill_between(steps, values.min(0), values.max(0),color=COLORS[kind],alpha=.12)
    ax.set(xlabel='Training updates',ylabel='Validation bits/byte (lower is better)')
    ax.grid(alpha=.2);ax.legend(fontsize=9);fig.tight_layout()
    fig.savefig(ROOT/'figures/evidence_learning.pdf');plt.close(fig)
    r = accountable['evidence'][0]
    x = np.array(r['thresholds'])
    fig, ax = plt.subplots(figsize=(7.8,3.7))
    ax.plot(x,100*np.array(r['calibration']['mean']),label='Observable harm estimate',marker='o',color='#176b87',ms=3)
    ax.plot(x,100*np.array(r['calibration']['upper_bound']),label='Simultaneous upper bound',ls='--',color='#bb6633')
    ax.plot(x,100*np.array(r['hidden_harm_diagnostic']),label='Hidden-label diagnostic',ls=':',color='#555555')
    ax.axhline(5,color='#777777',ls='-.',label='Risk target: 5%')
    ax.axvline(r['selected_threshold'],color='#277442',alpha=.6,label='Selected threshold')
    ax.set(xlabel='Assistance threshold (1 = abstain)',ylabel='Harm per decision (%)')
    ax.grid(alpha=.2);ax.legend(fontsize=8);fig.tight_layout()
    fig.savefig(ROOT/'figures/accountable_frontier.pdf');plt.close(fig)
    provenance = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted((ROOT/'src').glob('*.py'))}
    provenance['evidence_protocol.md']=hashlib.sha256((ROOT/'evidence_protocol.md').read_bytes()).hexdigest()
    write('evidence_provenance.json',json.dumps(provenance,indent=2))
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    main()
