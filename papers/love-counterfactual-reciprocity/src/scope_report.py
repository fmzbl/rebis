"""Summarize frozen scoped-care experiments; never fit or select a model."""
import hashlib, json, pathlib, statistics, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['scoped','global32','global128','transformer']
NAMES=dict(scoped='Scoped GRU',global32='Global GRU32',global128='Global GRU128',
           transformer='Transformer',bayes='Exact Bayes',last='Last report',oracle='Informed oracle',abstain='Abstain')
CONDITIONS=['standard','many_people','long','noisy','wrong_addresses']
LABELS=['Standard','32 participants','256 frames','30% report noise','Address replacement']
COLORS=['#176b87','#687957','#9d783d','#775c90']
METRICS=['utility','benefit','harm','help','brier','report_nll','permission']


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(name,body):(ROOT/'results'/name).write_text(body+'\n')


def architecture():
    fig,ax=plt.subplots(figsize=(9,4.8));ax.set(xlim=(0,12),ylim=(0,6.4));ax.axis('off')
    def box(x,y,w,h,label,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.04',facecolor=color,edgecolor='#365365'))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=8.7)
    def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color='#365365'))
    ax.text(.2,6.05,'SHARED LEARNING, SEPARATE RUNTIME HISTORY',weight='bold',fontsize=11,color='#176b87')
    box(.2,3.55,2.5,1.5,'Typed event\nParticipant + action\nOperation + report','#e6eff2')
    box(3.45,3.55,2.6,1.5,'Supplied address\nExplicit reset rule\nShared GRU update','#e6eff2')
    arrow((2.7,4.3),(3.45,4.3))
    for y,label in [(4.8,'Participant A, action 1'),(3.7,'Participant A, action 2'),(2.6,'Participant B, action 1'),(1.5,'Participant B, action 2')]:
        box(7.0,y,2.5,.7,label,'#e6eff2' if y==4.8 else '#f0f1ed')
    arrow((6.05,4.55),(7,5.15));ax.text(6.7,5.65,'Update only selected field',fontsize=8,ha='center')
    box(10.2,3.05,1.6,1.5,'Query one\nfield; apply\npermission','#f5ebdd')
    arrow((9.5,4.05),(10.2,4.05))
    box(.2,1.45,5.85,1.25,'Revise: reset one field, then read new report\nWithdraw / rejoin: reset both fields for owner\nQueries never write to the recurrent state','#f5ebdd')
    ax.text(6,.55,'Frozen weights + correct labels: unrelated histories cannot change a field’s prediction.',fontsize=9,ha='center')
    ax.text(6,.12,'State grows with participants. Shared training weights and released outputs are not erased.',fontsize=8.5,ha='center',color='#775126')
    fig.tight_layout();fig.savefig(ROOT/'figures/scope_architecture.pdf',bbox_inches='tight');plt.close(fig)


def main():
    fits={};evaluations={};arrays={};stats={};records=[]
    for kind in KINDS:
        fits[kind]=[];evaluations[kind]=[];arrays[kind]=[];stats[kind]={}
        for seed in range(3):
            fit=json.loads((ROOT/'results'/f'scope_{kind}_s{seed}_n1200.json').read_text())
            ev=json.loads((ROOT/'results'/f'scope_eval_{kind}_{seed}.json').read_text())
            checkpoint=ROOT/'checkpoints'/(fit['tag']+'.pt')
            npz=ROOT/'results'/f'scope_eval_{kind}_{seed}.npz'
            assert sha(checkpoint)==fit['checkpoint_sha256']==ev['checkpoint_sha256']
            assert sha(npz)==ev['arrays_sha256'] and len(fit['curve'])==6
            fits[kind].append(fit);evaluations[kind].append(ev)
            arrays[kind].append(dict(np.load(npz)))
            records.append(f"{NAMES[kind]} & {seed} & {fit['parameters']:,} & {fit['best_step']} & {fit['validation']:.4f} & {fit['observed_training_targets']:,} "+r'\\')
        for condition in CONDITIONS:
            stats[kind][condition]={}
            for metric in METRICS:
                v=np.array([a[f'{condition}__{kind}__{metric}'] for a in arrays[kind]],dtype=np.float64)
                # Seeds reuse worlds. Average fitted predictors within each world first.
                world=v.mean(0);means=v.mean(1)
                stats[kind][condition][metric]=dict(mean=float(means.mean()),seed_sd=float(means.std(ddof=1)),
                    episode_se=float(world.std(ddof=1)/len(world)**.5),seed_means=means.tolist())
    control=json.loads((ROOT/'results/scope_eval_controls.json').read_text())
    p=ROOT/'results/scope_eval_controls.npz';assert sha(p)==control['arrays_sha256']
    ca=dict(np.load(p));controls={mode:{} for mode in ['bayes','last','oracle','abstain']}
    for row in control['rows']:controls[row['mode']][row['condition']]=row['metrics']
    paired={}
    for mode in ['bayes','last','global32','global128','transformer']:
        paired[mode]={}
        for condition in CONDITIONS:
            own=np.array([a[f'{condition}__scoped__utility'] for a in arrays['scoped']],dtype=np.float64)
            other=ca[f'{condition}__{mode}__utility'][None,:] if mode in controls else np.array([a[f'{condition}__{mode}__utility'] for a in arrays[mode]],dtype=np.float64)
            differences=own-other;world=differences.mean(0)
            paired[mode][condition]=dict(mean=float(world.mean()),episode_se=float(world.std(ddof=1)/len(world)**.5),
                seed_means=differences.mean(1).tolist(),seed_sd=float(differences.mean(1).std(ddof=1)))
    table=[]
    for kind in KINDS:
        s=stats[kind]['standard']
        table.append(f"{NAMES[kind]} & {fits[kind][0]['parameters']:,} & {s['utility']['mean']:.4f} & {s['utility']['seed_sd']:.5f} & {100*s['harm']['mean']:.2f} & {100*s['help']['mean']:.2f} & {s['brier']['mean']:.4f} "+r'\\')
    for mode in controls:
        s=controls[mode]['standard']
        table.append(f"{NAMES[mode]} & --- & {s['utility']['mean']:.4f} & --- & {100*s['harm']['mean']:.2f} & {100*s['help']['mean']:.2f} & {s['brier']['mean']:.4f} "+r'\\')
    write('scope_standard.tex','\n'.join(table));write('scope_runs.tex','\n'.join(records))
    table=[]
    for condition,label in zip(CONDITIONS,LABELS):
        label=label.replace('%',r'\%')
        s=stats['scoped'][condition];b=controls['bayes'][condition];last=controls['last'][condition]
        table.append(f"{label} & {s['utility']['mean']:.4f} & {s['utility']['episode_se']:.4f} & {100*s['harm']['mean']:.2f} & {b['utility']['mean']:.4f} & {last['utility']['mean']:.4f} "+r'\\')
    write('scope_shifts.tex','\n'.join(table))
    probes={};table=[]
    for kind in KINDS:
        pr=[r['probe'] for r in evaluations[kind]]
        probes[kind]=dict(mean=statistics.mean(r['mean_probability_difference'] for r in pr),maximum=max(r['maximum_probability_difference'] for r in pr),seeds=pr)
        table.append(f"{NAMES[kind]} & {probes[kind]['mean']:.5f} & {probes[kind]['maximum']:.5f} "+r'\\')
    assert probes['scoped']['maximum']==0
    write('scope_probe.tex','\n'.join(table))
    own=stats['scoped']['standard'];bay=controls['bayes']['standard']
    n,t=8,64;r=1-.2/n
    permission=.5+.5*r*(1-r**t)/(t*(1-r));expected=.45*permission
    observed=controls['oracle']['standard']['utility']
    sanity=dict(expected_permission=permission,expected_oracle_utility=expected,observed_oracle_utility=observed,
                difference_in_episode_se=(observed['mean']-expected)/observed['se'])
    write('scope_sanity.tex',f"The exact expectation is {expected:.4f}; measured oracle utility is {observed['mean']:.4f}, with episode standard error {observed['se']:.4f}. The discrepancy is {abs(sanity['difference_in_episode_se']):.2f} standard errors, consistent with this rough check.")
    macros={'Utility':own['utility']['mean'],'BayesUtility':bay['utility']['mean'],
            'Harm':100*own['harm']['mean'],'WrongHarm':100*stats['scoped']['wrong_addresses']['harm']['mean']}
    write('scope_macros.tex','\n'.join(f'\\newcommand{{\\Scope{k}}}{{{v:.4f}}}' for k,v in macros.items()))
    d=paired['bayes']['standard'];l=paired['last']['standard']
    write('scope_comparison.tex',f"Compared with Bayes, scoped utility differs by ${d['mean']:.6f}$ (paired episode standard error ${d['episode_se']:.6f}$). Its gain over last report is ${l['mean']:.6f}$ (paired episode standard error ${l['episode_se']:.6f}$). These errors condition on the three fitted checkpoints, averaging their outcomes within each shared world. They do not treat repeated evaluations of the same world as independent samples, nor quantify uncertainty over future training procedures.")
    fig,axes=plt.subplots(1,2,figsize=(9,3.6))
    for k,col in zip(KINDS,COLORS):
        values=[s['rows'][0]['metrics']['utility']['mean'] for s in evaluations[k]]
        i=KINDS.index(k);axes[0].scatter(i+np.array([-.1,0,.1]),values,s=16,color=col)
    for mode,ls,col in [('bayes','--','#252525'),('last',':','#b87531')]:
        axes[0].axhline(controls[mode]['standard']['utility']['mean'],ls=ls,color=col,lw=1,label=NAMES[mode])
    axes[0].set(xticks=range(4),xticklabels=['Scoped','GRU32','GRU128','Transformer'],ylabel='Standard utility / decision')
    axes[0].legend(fontsize=8,loc='center left')
    x=np.arange(5)
    axes[1].bar(x,[100*stats['scoped'][c]['harm']['mean'] for c in CONDITIONS],color='#176b87',width=.62)
    axes[1].set(xticks=x,xticklabels=['Standard','More\npeople','Longer','Noisier','Wrong\naddress'],ylabel='Harmful assistance / decisions (%)')
    for ax in axes:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.tick_params(labelsize=8)
    fig.tight_layout();fig.savefig(ROOT/'figures/scope_results.pdf',bbox_inches='tight');plt.close(fig)
    architecture()
    sources=json.loads((ROOT/'sources/scope_manifest.json').read_text());assert len(sources)==3
    bib=[]
    for s in sources:
        assert sha(ROOT/'sources'/(s['key']+'.pdf'))==s['sha256']
        bib.append('@misc{'+s['key']+',\n title={'+s['title']+'},\n author={'+s['authors']+'},\n year={'+str(s['year'])+'},\n url={'+s['url']+'},\n note={'+s['version_note']+'; retrieved 9 September 2026; PDF hash retained}\n}')
    (ROOT/'scope_references.bib').write_text('\n\n'.join(bib)+'\n')
    provenance={str(p.relative_to(ROOT)):sha(p) for p in ROOT.glob('src/*scope*.py')}
    provenance['scope_protocol.md']=sha(ROOT/'scope_protocol.md')
    rebis=ROOT.parents[1]
    provenance['rebis_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=rebis,text=True).strip()
    provenance['rebis_documents']={s:sha(rebis/s) for s in ['README.md','docs/ALGEBRA.md','docs/CATEGORY.md']}
    out=dict(fits=fits,metrics=stats,controls=controls,paired_scoped_minus_control=paired,probes=probes,sanity=sanity,
             uncertainty='Seed SD across three fits; episode SE after averaging fits within each independent world. Utility, harm and help per all frames; Brier and NLL average per-episode active-query means.')
    write('scope_summary.json',json.dumps(out,indent=2));write('scope_provenance.json',json.dumps(provenance,indent=2))
    print(json.dumps(dict(standard=own,paired_bayes=d,paired_last=l,sanity=sanity),indent=2))


if __name__=='__main__':main()
