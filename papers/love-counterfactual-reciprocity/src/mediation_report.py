"""Generate the paper's comparisons from completed fits and frozen evaluations."""
import hashlib,json,math,pathlib,statistics,subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['bayes','uniform','learned','gru','transformer']
DUAL=KINDS[:3]
NAMES=dict(bayes='Outcome weights',uniform='Uniform pool',learned='Learned gate',gru='Single GRU',transformer='Transformer')
COLORS=['#176b87','#ab7b35','#68784d','#766492','#666666']


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,text):(ROOT/'results'/name).write_text(text+'\n')


def diagram():
    fig,ax=plt.subplots(figsize=(9,4.1));ax.set(xlim=(0,12),ylim=(0,6));ax.axis('off')
    def box(x,y,w,h,label,color='#e8f1f4'):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.04',facecolor=color,edgecolor='#355265'))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=8.5)
    def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color='#355265'))
    box(.2,2.2,1.8,1.2,'Observed input\nbyte or report')
    box(2.9,3.7,2.3,1.1,'Branch 1\nOwn recurrent state')
    box(2.9,.8,2.3,1.1,'Branch 2\nOwn recurrent state')
    arrow((2,2.8),(2.9,4.25));arrow((2,2.8),(2.9,1.35))
    box(6.05,2.15,2.25,1.3,'Preserve both\nnext-outcome\ndistributions')
    arrow((5.2,4.25),(6.05,3.1));arrow((5.2,1.35),(6.05,2.5))
    box(9.1,2.15,2.55,1.3,'Weighted forecast\nPredict next byte /\nchoose permitted help')
    arrow((8.3,2.8),(9.1,2.8))
    box(6.05,4.55,5.6,.95,'Compare previous forecasts with the new observation\nAccumulate log likelihood; update branch weights','#f5ebdd')
    arrow((2,3.05),(6.05,4.8));arrow((10.3,4.55),(10.3,3.45))
    box(6.05,.8,5.6,.75,'Exploratory third proposal: retain the uniform blend','#f5ebdd')
    arrow((10.3,1.55),(10.3,2.15))
    ax.text(6,.15,'Feedback changes influence. Both branches still execute; no future target enters the weights.',ha='center',fontsize=9)
    fig.tight_layout();fig.savefig(ROOT/'figures/mediation_architecture.pdf',bbox_inches='tight');plt.close(fig)


def main():
    runs={};evs={};arrays={};summary={};records=[]
    for task in ['language','care']:
        runs[task]={};evs[task]={};arrays[task]={};summary[task]={}
        for kind in KINDS:
            runs[task][kind]=[];evs[task][kind]=[];arrays[task][kind]=[]
            for seed in range(3):
                n=1200 if task=='language' else 1000
                fit=json.loads((ROOT/'results'/f'mediation_{task}_{kind}_s{seed}_n{n}.json').read_text())
                ev=json.loads((ROOT/'results'/f'mediation_eval_{task}_{kind}_{seed}.json').read_text())
                npz=ROOT/'results'/f'mediation_eval_{task}_{kind}_{seed}.npz'
                assert sha(ROOT/'checkpoints'/(fit['tag']+'.pt'))==fit['checkpoint_sha256']==ev['checkpoint_sha256']
                assert sha(npz)==ev['arrays_sha256']
                runs[task][kind].append(fit);evs[task][kind].append(ev);arrays[task][kind].append(dict(np.load(npz)))
                records.append(f"{task.title()} & {NAMES[kind]} & {seed} & {fit['best_step']} & {fit['validation']:.4f} "+r'\\')
            ss={}
            for key in arrays[task][kind][0]:
                v=np.array([a[key] for a in arrays[task][kind]],dtype=np.float64);means=v.mean(1);world=v.mean(0)
                ss[key]=dict(mean=float(means.mean()),seed_sd=float(means.std(ddof=1)),world_se=float(world.std(ddof=1)/len(world)**.5),seed_means=means.tolist())
            summary[task][kind]=ss
    controls=json.loads((ROOT/'results/mediation_eval_controls.json').read_text());cp=ROOT/'results/mediation_eval_controls.npz'
    assert sha(cp)==controls['arrays_sha256'];ca=dict(np.load(cp))
    def value(task,kind,condition,mode,metric):return summary[task][kind][f'{condition}__{mode}__{metric}']
    language=[];care=[];frozen=[];bounds=[]
    for kind in KINDS:
        rr=runs['language'][kind];a=value('language',kind,'bytes128',kind,'bpb');b=value('language',kind,'bytes512',kind,'bpb')
        language.append(f"{NAMES[kind]} & {rr[0]['parameters']:,} & {rr[0]['used_parameters']:,} & {a['mean']:.4f} & {a['seed_sd']:.4f} & {b['mean']:.4f} & {b['seed_sd']:.4f} "+r'\\')
        rr=runs['care'][kind];a=value('care',kind,'standard',kind,'utility');h=value('care',kind,'standard',kind,'harm');br=value('care',kind,'standard',kind,'brier')
        care.append(f"{NAMES[kind]} & {rr[0]['parameters']:,} & {a['mean']:.4f} & {a['seed_sd']:.4f} & {100*h['mean']:.2f} & {br['mean']:.4f} "+r'\\')
    for row in controls['rows']:
        if row['condition']=='standard' and row['mode'] in ['nominal','oracle','abstain']:
            name={'nominal':'Exact filter','oracle':'Informed oracle','abstain':'Abstain'}[row['mode']];m=row['metrics']
            care.append(f"{name} & --- & {m['utility']['mean']:.4f} & --- & {100*m['harm']['mean']:.2f} & {m['brier']['mean']:.4f} "+r'\\')
    for task,condition,metric in [('language','bytes128','bpb'),('care','standard','utility')]:
        for kind in DUAL:
            vals=[]
            for mode in ['bayes','uniform','coalition','learned','branch0','branch1']:
                vals.append('---' if mode=='learned' and kind!='learned' else f"{value(task,kind,condition,mode,metric)['mean']:.4f}")
            frozen.append(f"{task.title()} & {NAMES[kind]} & "+' & '.join(vals)+r' \\')
            b=[next(v for v in ev['bounds'] if v['condition']==condition) for ev in evs[task][kind]]
            bounds.append(f"{task.title()} & {NAMES[kind]} & {max(r['identity_error'] for r in b):.2g} & {max(r['maximum_excess_nats'] for r in b):.6f} & {statistics.mean(r['diversity'] for r in b):.4f} & {statistics.mean(r['max_weight'] for r in b):.4f} "+r'\\')
    write('mediation_language.tex','\n'.join(language));write('mediation_care.tex','\n'.join(care));write('mediation_frozen.tex','\n'.join(frozen));write('mediation_bounds.tex','\n'.join(bounds));write('mediation_runs.tex','\n'.join(records))
    shifts=[]
    conditions=['standard','long','fast_change','noisy','stable']
    for c in conditions:
        native=value('care','bayes',c,'bayes','utility')['mean'];harm=value('care','bayes',c,'bayes','harm')['mean']
        uniform=value('care','uniform',c,'uniform','utility')['mean'];gru=value('care','gru',c,'gru','utility')['mean']
        nominal=ca[f'{c}__nominal__utility'].mean();matched=ca[f'{c}__matched__utility'].mean()
        label=c.replace('_',' ')
        shifts.append(f"{label.title()} & {native:.4f} & {100*harm:.2f} & {uniform:.4f} & {gru:.4f} & {nominal:.4f} & {matched:.4f} "+r'\\')
    write('mediation_shifts.tex','\n'.join(shifts))
    paired={}
    for task,condition,metric in [('language','bytes128','bpb'),('language','bytes512','bpb'),('care','standard','utility')]:
        key=task+'_'+condition;paired[key]={}
        own=np.array([a[f'{condition}__bayes__{metric}'] for a in arrays[task]['bayes']],dtype=np.float64)
        for kind in ['uniform','learned','gru','transformer']:
            other=np.array([a[f'{condition}__{kind}__{metric}'] for a in arrays[task][kind]],dtype=np.float64)
            ds=own-other
            paired[key][kind]=dict(mean=float(ds.mean()),seed_sd=float(ds.mean(1).std(ddof=1)),seed_differences=ds.mean(1).tolist(),world_se=float(ds.mean(0).std(ddof=1)/ds.shape[1]**.5))
        frozen=np.array([a[f'{condition}__uniform__{metric}'] for a in arrays[task]['bayes']],dtype=np.float64);ds=own-frozen
        paired[key]['same_branches_uniform']=dict(mean=float(ds.mean()),seed_differences=ds.mean(1).tolist(),world_se=float(ds.mean(0).std(ddof=1)/ds.shape[1]**.5))
    language_delta=paired['language_bytes128']['same_branches_uniform'];care_delta=paired['care_standard']['same_branches_uniform']
    write('mediation_interpretation.tex',
          f"For the outcome-trained frozen branches, replacing uniform pooling with likelihood weighting changes 128-byte test loss by ${language_delta['mean']:+.5f}$ bits per byte. "
          f"It changes standard simulated utility by ${care_delta['mean']:+.5f}$. "
          "These are matched-branch interventions, separating mediation from differences in learned representations. "
          "Paired seed differences and all constituent forecasts are retained. Window sampling errors do not account for dependence between nearby text windows; the three-seed comparison is descriptive, not a population-level architecture ranking.")
    coalition_rows=[]
    for kind in DUAL:
        for task,c,metric in [('language','bytes128','bpb'),('language','bytes512','bpb'),('care','standard','utility')]:
            coal=value(task,kind,c,'coalition',metric)['mean'];plain=value(task,kind,c,'bayes',metric)['mean'];uniform=value(task,kind,c,'uniform',metric)['mean']
            coalition_rows.append(dict(task=task,condition=c,trained_kind=kind,coalition=coal,bayes=plain,uniform=uniform))
    write('mediation_coalition_interpretation.tex',
          'On the uniformly trained branches, the exploratory three-proposal readout obtains '
          f"{value('language','uniform','bytes128','coalition','bpb')['mean']:.4f} bits per byte, "
          f"versus {value('language','uniform','bytes128','uniform','bpb')['mean']:.4f} for retaining their uniform readout "
          f"and {value('language','uniform','bytes128','bayes','bpb')['mean']:.4f} for weighting only individual branches. "
          'This comparison reuses inspected test data and does not count as an independent confirmation. '
          'Every trained dual condition receives the extension; none is silently excluded.')
    regret=value('care','bayes','standard','bayes','conditional_regret')['mean']
    regretbound=value('care','bayes','standard','bayes','conditional_regret_bound')['mean']
    write('mediation_decision.tex',f"For the outcome-trained predictor in the standard environment, mean conditional utility regret is {regret:.5f}; the mean pointwise upper bound is {regretbound:.5f}. Evaluation checks the inequality at every decision for all frozen readouts under all five conditions. The bound uses the known simulator's exact conditional probabilities, not hidden inputs supplied to the neural policy.")
    macros={
      'Text':value('language','bayes','bytes128','bayes','bpb')['mean'],
      'UniformText':value('language','uniform','bytes128','uniform','bpb')['mean'],
      'GruText':value('language','gru','bytes128','gru','bpb')['mean'],
      'Care':value('care','bayes','standard','bayes','utility')['mean'],
      'Harm':100*value('care','bayes','standard','bayes','harm')['mean']}
    write('mediation_macros.tex','\n'.join(f'\\newcommand{{\\Mediation{k}}}{{{v:.4f}}}' for k,v in macros.items()))
    fig,axes=plt.subplots(1,2,figsize=(9,3.4))
    for i,(kind,color) in enumerate(zip(KINDS,COLORS)):
        for ax,task,c,m in [(axes[0],'language','bytes128','bpb'),(axes[1],'care','standard','utility')]:
            vals=value(task,kind,c,kind,m)['seed_means'];ax.scatter(i+np.array([-.09,0,.09]),vals,s=18,color=color)
            ax.plot([i-.2,i+.2],[np.mean(vals)]*2,color=color,lw=1)
    for ax in axes:ax.set_xticks(range(5),['Outcome','Uniform','Gate','GRU','Attention']);ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.tick_params(labelsize=8)
    axes[0].set_ylabel('Test bits / byte (128-byte windows)');axes[1].set_ylabel('Standard care utility')
    axes[1].axhline(ca['standard__nominal__utility'].mean(),ls='--',lw=1,color='#444444',label='Exact filter');axes[1].legend(fontsize=8)
    fig.tight_layout();fig.savefig(ROOT/'figures/mediation_results.pdf',bbox_inches='tight');plt.close(fig);diagram()
    sources=json.loads((ROOT/'sources/mediation_manifest.json').read_text());bib=[]
    for s in sources:
        assert sha(ROOT/'sources'/(s['key']+'.pdf'))==s['sha256']
        bib.append('@misc{'+s['key']+',\n title={'+s['title']+'},\n author={'+s['authors']+'},\n year={'+str(s['year'])+'},\n url={'+s['url']+'},\n note={'+s['version_note']+'; retrieved 9 September 2026; PDF hash retained}\n}')
    (ROOT/'mediation_references.bib').write_text('\n\n'.join(bib)+'\n')
    provenance={str(p.relative_to(ROOT)):sha(p) for p in ROOT.glob('src/*mediation*.py')};provenance['protocol_sha256']=sha(ROOT/'mediation_protocol.md')
    provenance['shared_dependencies']={name:sha(ROOT/name) for name in ['src/commitment.py','src/train.py','src/care.py','src/fetch_scope.py','data/manifest.json']}
    rebis=ROOT.parents[1];provenance['rebis_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=rebis,text=True).strip()
    provenance['rebis_documents']={s:sha(rebis/s) for s in ['src/std/dialectic.rebis','src/std/assurance.rebis','docs/ALGEBRA.md']}
    out=dict(runs=runs,metrics=summary,paired=paired,controls=controls,coalition_comparisons=coalition_rows,
             maximum_coalition_identity_error=max(float(a[k].max()) for task in arrays.values() for records in task.values() for a in records for k in a if k.endswith('__coalition_identity')),
             maximum_coalition_stream_error=max(ev['coalition_stream_error'] or 0. for task in evs.values() for records in task.values() for ev in records),
             maximum_identity_error=max(b['identity_error'] for task in evs.values() for records in task.values() for ev in records for b in ev['bounds']),
             maximum_trained_stream_error=max(ev['trained_stream_error'] for task in evs.values() for records in task.values() for ev in records),
             note='Thirty fresh fits. No new text corpus. Bayesian sequence mixing is established prior art; log-loss bounds do not imply welfare guarantees.')
    write('mediation_summary.json',json.dumps(out,indent=2));write('mediation_provenance.json',json.dumps(provenance,indent=2))
    readme=ROOT/'README.md';text=readme.read_text();begin='<!-- mediation_results -->';end='<!-- /mediation_results -->'
    if end not in text:text=text.replace(begin,begin+'\n'+end)
    table=['Three-seed means from the fresh cohort:', '',
           '| Trained model | Text bits/byte ↓ | Care utility ↑ | Harm / decisions |',
           '|---|---:|---:|---:|']
    for k in KINDS:
        table.append(f"| {NAMES[k]} | {value('language',k,'bytes128',k,'bpb')['mean']:.4f} | {value('care',k,'standard',k,'utility')['mean']:.4f} | {100*value('care',k,'standard',k,'harm')['mean']:.2f}% |")
    table+=['',
       f"On the same uniformly trained branches, text scores are **{value('language','uniform','bytes128','uniform','bpb')['mean']:.4f}** with uniform pooling, **{value('language','uniform','bytes128','bayes','bpb')['mean']:.4f}** when weighting only individual branches, and **{value('language','uniform','bytes128','coalition','bpb')['mean']:.4f}** with the exploratory third proposal.", '',
       'The three-proposal guarantee preserves an available blend, but does not guarantee improving it. The fresh single GRU remains the stronger text baseline in this cohort. No revolutionary or state-of-the-art architecture advantage is established.']
    a=text.index(begin)+len(begin);b=text.index(end,a);readme.write_text(text[:a]+'\n\n'+'\n'.join(table)+'\n\n'+text[b:])
    print(json.dumps(dict(macros=macros,paired=paired,identity_error=out['maximum_identity_error']),indent=2))


if __name__=='__main__':main()
