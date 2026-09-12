"""Generate manuscript tables, figures and provenance from the complete cohort."""
import hashlib,html,json,pathlib,statistics,subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['full','diagonal','scalar','gru','transformer']
NAMES=dict(full='Full ridge',diagonal='Diagonal',scalar='Scalar',gru='GRU',transformer='Transformer')
COLORS=['#176b87','#b66b31','#697837','#605e82','#62676b']


def write(name,body):
    (ROOT/'results'/name).write_text(body+'\n')


def diagram():
    fig,ax=plt.subplots(figsize=(9,5));ax.set(xlim=(0,12),ylim=(0,7));ax.axis('off')
    def box(x,y,w,h,label,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.05',facecolor=color,edgecolor='#35505f'))
        ax.text(x+w/2,y+h/2,label,fontsize=8.5,ha='center',va='center')
    def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color='#35505f'))
    ax.text(.2,6.5,'TRAINED SEQUENCE MODEL',fontsize=10,weight='bold',color='#176b87')
    box(.2,4.5,2.5,1.2,'Bytes / contextual state\nLocal causal convolution\nLearned key, value, gates','#e7f0f4')
    box(3.6,4.5,2.35,1.2,'Retain key-key A\nand key-value B\nAffine prefix scan','#e7f0f4')
    box(6.9,4.5,2.2,1.2,'Solve ridge system\nRead and gate\nResidual update','#e7f0f4')
    box(10,4.5,1.8,1.2,'Next-byte\nprobabilities','#e7f0f4')
    arrow((2.7,5.1),(3.6,5.1));arrow((5.95,5.1),(6.9,5.1));arrow((9.1,5.1),(10,5.1))
    ax.text(6,3.8,'Contextual features can retain a removed token\'s influence. No full-model erasure theorem.',ha='center',fontsize=8)
    ax.plot([.1,11.9],[3.3,3.3],color='#aaaaaa',ls='--',lw=.8)
    ax.text(.2,2.85,'OWNED, INDEPENDENT RECORDS',fontsize=10,weight='bold',color='#775126')
    box(.2,.95,2.5,1.2,'Owner + record identity\nFixed key and value\nActive factor ledger','#f6efdf')
    box(3.6,.95,2.35,1.2,'Add / replace / withdraw\nSubtract identified factors\nUpdate A and B','#f6efdf')
    box(6.9,.95,2.2,1.2,'Same ridge solve\nWithin owner branch','#f6efdf')
    box(10,.95,1.8,1.2,'Permitted help\nor abstention','#f6efdf')
    arrow((2.7,1.55),(3.6,1.55));arrow((5.95,1.55),(6.9,1.55));arrow((9.1,1.55),(10,1.55))
    ax.text(6,.3,'Exact equality to retained-factor reconstruction; record storage grows with the active set.',ha='center',fontsize=8)
    fig.tight_layout();fig.savefig(ROOT/'figures/commitment_architecture.pdf',bbox_inches='tight');plt.close(fig)


def main():
    runs={};table=[];records=[]
    for kind in KINDS:
        runs[kind]=[]
        for seed in range(3):
            r=json.loads((ROOT/'results'/f'commitment_{kind}_s{seed}_n1800.json').read_text())
            assert r['seed']==seed and r['kind']==kind and len(r['curve'])==9
            p=ROOT/'checkpoints'/(r['tag']+'.pt')
            assert hashlib.sha256(p.read_bytes()).hexdigest()==r['checkpoint_sha256']
            runs[kind].append(r)
            records.append(f"{NAMES[kind]} & {seed} & {r['best_step']} & {r['validation_bpb']:.4f} & {r['test_bpb']:.4f} \\\\")
    means={kind:dict(test=statistics.mean(r['test_bpb'] for r in rr),
                    validation=statistics.mean(r['validation_bpb'] for r in rr),
                    sd=statistics.stdev(r['test_bpb'] for r in rr),parameters=rr[0]['parameters']) for kind,rr in runs.items()}
    for kind,m in means.items():
        table.append(f"{NAMES[kind]} & {m['parameters']:,} & {m['validation']:.4f} & {m['test']:.4f} & {m['sd']:.4f} \\\\")
    write('commitment_language.tex','\n'.join(table));write('commitment_runs.tex','\n'.join(records))
    paired={}
    for kind in KINDS[1:]:
        differences=[a['test_bpb']-b['test_bpb'] for a,b in zip(runs['full'],runs[kind])]
        paired[kind]=dict(differences=differences,mean=statistics.mean(differences),sd=statistics.stdev(differences),
                          wins=sum(d<0 for d in differences))
    write('commitment_language_interpretation.tex',
          f"Full ridge obtains {means['full']['test']:.4f} bits per byte, versus "
          f"{means['diagonal']['test']:.4f} for the diagonal geometry control and "
          f"{means['scalar']['test']:.4f} for scalar geometry. "
          f"It wins {paired['diagonal']['wins']} of three paired seeds against diagonal and "
          f"{paired['scalar']['wins']} against scalar. "
          f"The fresh GRU and Transformer obtain {means['gru']['test']:.4f} and "
          f"{means['transformer']['test']:.4f}. "
          f"Full ridge wins {paired['gru']['wins']} of three paired seeds against GRU and "
          f"{paired['transformer']['wins']} against Transformer. "
          "Its differences from diagonal and scalar geometry average less than "
          "0.001 bits per byte, with mixed signs across seeds. The full solve therefore "
          "has no convincing demonstrated advantage over those simpler controls. "
          "The full-minus-control seed differences and complete learning curves are retained. "
          "Three seeds and a small previously inspected corpus cannot establish a general architecture ranking.")
    geometry=json.loads((ROOT/'results/commitment_geometry.json').read_text())['episodes']
    geo={};table=[]
    keys=['full_mse','diagonal_mse','scalar_mse','full_rescaled_mse','diagonal_rescaled_mse','scalar_rescaled_mse','zero_mse']
    for c in (0.,.8,.98):
        rr=[r for r in geometry if r['correlation']==c];assert len(rr)==200
        geo[c]={k:dict(mean=statistics.mean(r[k] for r in rr),se=statistics.stdev(r[k] for r in rr)/200**.5) for k in keys}
        table.append(f"{c:.2f} & "+' & '.join(f"{geo[c][k]['mean']:.4f}" for k in keys)+r' \\')
    write('commitment_geometry.tex','\n'.join(table))
    replace=max(r['replacement_error'] for r in geometry);withdraw=max(r['withdrawal_error'] for r in geometry)
    write('commitment_geometry_interpretation.tex',
          "Full geometry generalizes substantially better in this deliberately linear diagnostic, "
          "even after each control fits an output gain on the observed records. "
          "This is evidence about solving a specified regression problem with fixed features. "
          "It does not predict the ranking when feature maps themselves are trained on byte loss. "
          f"Across all conditions, maximum replacement and withdrawal discrepancies against rebuilding "
          f"are {replace:.2g} and {withdraw:.2g}. "
          "These floating-point residuals agree with the algebraic identity; they are not privacy measurements.")
    macros=[]
    for kind in KINDS:macros.append(f"\\newcommand{{\\Commitment{kind.title()}BPB}}{{{means[kind]['test']:.3f}}}")
    write('commitment_macros.tex','\n'.join(macros))
    sources=json.loads((ROOT/'sources/commitment_manifest.json').read_text());assert len(sources)==5
    bib=[]
    for r in sources:
        assert hashlib.sha256((ROOT/'sources'/(r['key']+'.pdf')).read_bytes()).hexdigest()==r['sha256']
        title=html.unescape(r['title'][0]);authors=' and '.join(html.unescape(a) for a in r['authors'])
        authors=authors.replace('Arcas, Blaise Agüera y','Agüera y Arcas, Blaise')
        url=r['url']
        if r.get('version') is not None:url=f"https://arxiv.org/abs/{r['arxiv']}v{r['version']}"
        bib.append('@misc{'+r['key']+',\n  title={'+title+'},\n  author={'+authors+'},\n  year={'+r['date'][0][:4]+'},\n  url={'+url+'},\n  note={Retrieved 9 September 2026; version and PDF hash retained}\n}')
    (ROOT/'commitment_references.bib').write_text('\n\n'.join(bib)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(9,3.3))
    for i,kind in enumerate(KINDS):
        curves=np.array([[r['validation'] for r in run['curve']] for run in runs[kind]])
        steps=[r['step'] for r in runs[kind][0]['curve']]
        axes[0].plot(steps,curves.mean(0),label=NAMES[kind],color=COLORS[i])
        axes[0].fill_between(steps,curves.min(0),curves.max(0),color=COLORS[i],alpha=.1)
        values=[r['test_bpb'] for r in runs[kind]]
        axes[1].scatter(i+np.array([-.07,0,.07]),values,s=16,color=COLORS[i])
        axes[1].plot([i-.18,i+.18],[means[kind]['test']]*2,lw=2,color=COLORS[i])
    axes[0].set(xlabel='Optimizer updates',ylabel='Validation bits / byte');axes[0].legend(fontsize=6.5)
    axes[1].set(xticks=range(5),xticklabels=['Full','Diagonal','Scalar','GRU','Transformer'],ylabel='Test bits / byte')
    for ax in axes:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.tick_params(labelsize=8)
    fig.tight_layout();fig.savefig(ROOT/'figures/commitment_language.pdf',bbox_inches='tight');plt.close(fig)
    diagram()
    provenance={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('src/*commitment*.py')}
    provenance['protocol_sha256']=hashlib.sha256((ROOT/'commitment_protocol.md').read_bytes()).hexdigest()
    rebis=ROOT.parents[1]
    provenance['rebis_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=rebis,text=True).strip()
    provenance['rebis_documents']={s:hashlib.sha256((rebis/s).read_bytes()).hexdigest() for s in ['README.md','docs/ALGEBRA.md','docs/CATEGORY.md']}
    summary=dict(runs=runs,means=means,paired_full_minus_control=paired,geometry=geo,
                 replacement_error=replace,withdrawal_error=withdraw)
    write('commitment_summary.json',json.dumps(summary,indent=2));write('commitment_provenance.json',json.dumps(provenance,indent=2))
    print(json.dumps(dict(means=means,paired=paired),indent=2))


if __name__=='__main__':main()
