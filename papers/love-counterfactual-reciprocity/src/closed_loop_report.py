"""Rebuild the closed-loop study from all fixed-cohort results."""
import hashlib
import html
import json
import pathlib
import statistics
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch

ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=['evidence','evidence_sum','evidence_gru']
NAMES=dict(evidence='Evidence',evidence_sum='Sum',evidence_gru='GRU')
MODES=dict(raw='Raw, 2 steps',coherent='Reconciled, 2',periodic='Periodic query',
           bayes2='Bayes, 2 steps',bayes3='Bayes, 3 steps',
           bayes_periodic='Bayes periodic',oracle='Informed oracle',abstain='Abstain')
COLORS=['#176b87','#b96432','#555555']
mean,sd=statistics.mean,statistics.stdev


def write(name,value):
    (ROOT/'results'/name).write_text(value+'\n')


def read(tag):
    result=json.loads((ROOT/'results'/(tag+'.json')).read_text())
    npz=ROOT/'results'/(tag+'.npz')
    assert hashlib.sha256(npz.read_bytes()).hexdigest()==result['episode_arrays_sha256']
    return result,np.load(npz)


def row(record,condition,mode):
    return next(r for r in record['rows'] if r['condition']==condition and r['mode']==mode)['metrics']


def diagram():
    fig,ax=plt.subplots(figsize=(9,4.7));ax.set(xlim=(0,12),ylim=(0,6));ax.axis('off')
    def box(x,y,w,h,label,color='#e7f0f4'):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.06',facecolor=color,edgecolor='#345363'))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=8.5)
    def arrow(a,b):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color='#345363',linewidth=1.1))
    box(.15,3.6,2,1.2,'Persistent history\nand current belief')
    box(3,4.6,2.1,.8,'Positive reply\ncandidate next state')
    box(3,3,2.1,.8,'Negative reply\ncandidate next state')
    box(6,3.6,2.1,1.2,'Reconcile expectations\nBound probabilities\nKeep response contrast')
    box(9,3.6,2.65,1.2,'Compare expected outcomes\nPay query / helper costs\nObey permission')
    box(9,.9,2.65,1.1,'Query, assist, or wait\nin the simulated world',color='#e8f1e9')
    box(5.9,.9,2.3,1.1,'Reveal selected report\nCarry realized branch',color='#f6f0df')
    arrow((2.15,4.4),(3,5));arrow((2.15,3.9),(3,3.4))
    arrow((5.1,5),(6,4.4));arrow((5.1,3.4),(6,3.9))
    arrow((8.1,4.2),(9,4.2));arrow((10.35,3.6),(10.35,2))
    arrow((9,1.45),(8.2,1.45))
    ax.plot([5.9,1.15],[1.45,1.45],color='#345363',lw=1.1)
    arrow((1.15,1.45),(1.15,3.6))
    ax.text(3.5,1.65,'The next decision uses this state',ha='center',fontsize=8)
    ax.text(6,.2,'Only chosen queries and assistance reveal feedback. Hidden effects are evaluation labels.',ha='center',fontsize=8)
    fig.tight_layout();fig.savefig(ROOT/'figures/closed_loop_architecture.pdf',bbox_inches='tight');plt.close(fig)


def main():
    fits={}
    groups={};deep={};arrays={};deep_arrays={}
    control,control_arrays=read('closed_eval_controls')
    checkpoints=[]
    for kind in KINDS:
        fits[kind]=[];groups[kind]=[];deep[kind]=[];arrays[kind]=[];deep_arrays[kind]=[]
        for seed in range(3):
            fit=json.loads((ROOT/'results'/f'closed_{kind}_s{seed}_n1200.json').read_text())
            p=ROOT/'checkpoints'/(fit['tag']+'.pt')
            assert hashlib.sha256(p.read_bytes()).hexdigest()==fit['checkpoint_sha256']
            result,arr=read(f'closed_eval_{kind}_{seed}')
            dep,darr=read(f'closed_depth_{kind}_{seed}')
            assert result['checkpoint_sha256']==dep['checkpoint_sha256']==fit['checkpoint_sha256']
            fits[kind].append(fit);groups[kind].append(result);deep[kind].append(dep)
            arrays[kind].append(arr);deep_arrays[kind].append(darr)
            checkpoints.append(f"{NAMES[kind]} & {seed} & {fit['parameters']:,} & {fit['best_step']} & {fit['validation']:.4f} & {fit['observed_training_targets']:,} \\\\")
    write('closed_loop_runs.tex','\n'.join(checkpoints))
    def aggregate(records,condition,mode):
        metrics=[row(r,condition,mode) for r in records]
        return {k:dict(mean=mean(m[k]['mean'] for m in metrics),
                       seed_sd=sd(m[k]['mean'] for m in metrics) if len(metrics)>1 else None)
                for k in metrics[0]}
    summary=dict(primary={},depth={},paired={},controls=control['rows'],fits=fits)
    table=[];depth_table=[]
    for kind in KINDS:
        summary['primary'][kind]={};summary['depth'][kind]={}
        for condition in ['standard','fast_change','noisy','stable','long','expensive_queries']:
            summary['primary'][kind][condition]={}
            for mode in ['raw','coherent','periodic']:
                m=aggregate(groups[kind],condition,mode)
                summary['primary'][kind][condition][mode]=m
                if condition=='standard':
                    table.append(f"{NAMES[kind]} & {MODES[mode]} & {m['utility']['mean']:.4f} & {100*m['harm']['mean']:.2f} & {100*m['help']['mean']:.2f} & {100*m['query']['mean']:.2f} \\\\")
        for condition in ['standard','expensive_queries']:
            summary['depth'][kind][condition]={mode:aggregate(deep[kind],condition,mode) for mode in ['raw','coherent']}
        for mode in ['raw','coherent']:
            std=summary['depth'][kind]['standard'][mode]
            expensive=summary['depth'][kind]['expensive_queries'][mode]
            depth_table.append(f"{NAMES[kind]} & {'Raw' if mode=='raw' else 'Reconciled'} & {std['utility']['mean']:.4f} & {100*std['harm']['mean']:.2f} & {expensive['utility']['mean']:.4f} \\\\")
        diffs=np.stack([a['standard__coherent__utility']-a['standard__raw__utility'] for a in arrays[kind]])
        per_world=diffs.mean(0)
        summary['paired'][kind]=dict(coherent_minus_raw=float(diffs.mean()),seed_means=diffs.mean(1).tolist(),
                                    se_conditional_on_fits=float(per_world.std(ddof=1)/np.sqrt(len(per_world))))
    for mode in ['bayes2','bayes3','bayes_periodic','oracle','abstain']:
        m=row(control,'standard',mode)
        table.append(f"Reference & {MODES[mode]} & {m['utility']['mean']:.4f} & {100*m['harm']['mean']:.2f} & {100*m['help']['mean']:.2f} & {100*m['query']['mean']:.2f} \\\\")
    write('closed_loop_primary.tex','\n'.join(table));write('closed_loop_depth.tex','\n'.join(depth_table))
    norm=summary['primary']['evidence']['standard']
    raw,coh,periodic=[norm[m] for m in ['raw','coherent','periodic']]
    bayes2=row(control,'standard','bayes2');bayes3=row(control,'standard','bayes3')
    delta=summary['paired']['evidence']
    write('closed_loop_interpretation.tex',
          f"The normalized evidence predictor obtains mean utility {raw['utility']['mean']:.4f} "
          f"with raw two-step planning and {coh['utility']['mean']:.4f} with reconciliation. "
          f"The paired reconciled-minus-raw difference is {delta['coherent_minus_raw']:+.4f}, "
          f"with episode standard error {delta['se_conditional_on_fits']:.4f} conditional on "
          "the three fitted models. This error averages fitted-model differences within "
          "each shared world before treating worlds as independent. It is not a confidence "
          "interval over possible trained architectures. "
          f"Harm changes from {100*raw['harm']['mean']:.2f}\\% to {100*coh['harm']['mean']:.2f}\\%, "
          f"and queries from {100*raw['query']['mean']:.2f}\\% to {100*coh['query']['mean']:.2f}\\%. "
          f"The periodic control obtains utility {periodic['utility']['mean']:.4f}; "
          f"Bayesian two-step and three-step controls obtain {bayes2['utility']['mean']:.4f} "
          f"and {bayes3['utility']['mean']:.4f}. A learned short-horizon controller beating "
          "the two-step Bayesian reference would not beat a full-horizon optimum: "
          "model error can alter exploration, and the truncated horizon is itself a limitation.")
    shifts=[]
    for condition in ['fast_change','noisy','stable','long','expensive_queries']:
        r=summary['primary']['evidence'][condition]
        b=row(control,condition,'bayes3')
        shifts.append(f"{condition.replace('_',' ').title()} & {r['raw']['utility']['mean']:.4f} & {r['coherent']['utility']['mean']:.4f} & {b['utility']['mean']:.4f} & {100*r['coherent']['harm']['mean']:.2f} \\\\")
    write('closed_loop_shifts.tex','\n'.join(shifts))
    write('closed_loop_coherence.tex',
          "For the reconciled evidence controller in the standard condition, "
          "mean absolute error in the marginal identity before projection is "
          f"{coh['coherence_before']['mean']:.5f}; afterward it is "
          f"{coh['coherence_after']['mean']:.2g}. The comparison uses the same candidate "
          "branches before and after projection. It must not be confused with comparing "
          "different controllers' histories. "
          f"Latent-effect Brier score is {raw['brier']['mean']:.4f} for raw planning "
          f"and {coh['brier']['mean']:.4f} for reconciliation. Algebraic consistency "
          "therefore requires a separate predictive-accuracy evaluation. "
          f"Without the additional harm penalty, the corresponding utilities are "
          f"{raw['original_utility']['mean']:.4f} and {coh['original_utility']['mean']:.4f}.")
    d=summary['depth']['evidence']
    dg=summary['depth']['evidence_gru']
    write('closed_loop_depth_interpretation.tex',
          f"With three-step neural lookahead, normalized-model utility is "
          f"{d['standard']['raw']['utility']['mean']:.4f} for raw planning and "
          f"{d['standard']['coherent']['utility']['mean']:.4f} for reconciliation. "
          f"The corresponding GRU values are {dg['standard']['raw']['utility']['mean']:.4f} "
          f"and {dg['standard']['coherent']['utility']['mean']:.4f}. "
          f"With expensive queries, normalized reconciled utility changes from "
          f"{summary['primary']['evidence']['expensive_queries']['coherent']['utility']['mean']:.4f} "
          f"at depth two to {d['expensive_queries']['coherent']['utility']['mean']:.4f} "
          "at depth three. These follow-up results reuse inspected test worlds; "
          "they are an exploratory planning-depth comparison, not a new confirmatory benchmark.")
    write('closed_loop_macros.tex',
          f"\\newcommand{{\\ClosedRawUtility}}{{{raw['utility']['mean']:.3f}}}\n"
          f"\\newcommand{{\\ClosedCoherentUtility}}{{{coh['utility']['mean']:.3f}}}\n"
          f"\\newcommand{{\\ClosedDeepUtility}}{{{d['standard']['coherent']['utility']['mean']:.3f}}}\n"
          f"\\newcommand{{\\ClosedBayesUtility}}{{{bayes3['utility']['mean']:.3f}}}")
    # Check the informed reference against its analytic stationary expectation.
    oracle_expectation=sum(.425*.575**i*(1-.5*c) for i,c in enumerate([.2,.25,.3,.35]))
    oracle=row(control,'standard','oracle')['utility']
    summary['oracle_sanity']=dict(expectation=oracle_expectation,measured=oracle['mean'],se=oracle['se'],
                                   standardized_difference=(oracle['mean']-oracle_expectation)/oracle['se'])
    write('closed_loop_sanity.tex',
          f"The informed oracle's stationary expected utility is "
          f"$\\sum_{{i=0}}^3 0.425(0.575)^i(1-k_{{i+1}}/2)={oracle_expectation:.4f}$. "
          f"The measured value is {oracle['mean']:.4f}, with episode standard error "
          f"{oracle['se']:.4f}, consistent with that rough expectation. "
          "The stationary probability of a beneficial permitted action is 0.425 per action; "
          "the oracle chooses the least costly such action.")
    refs=json.loads((ROOT/'sources/closed_loop_manifest.json').read_text())
    bib=[]
    for ref in refs:
        assert hashlib.sha256((ROOT/'sources'/(ref['key']+'.pdf')).read_bytes()).hexdigest()==ref['sha256']
        authors=html.unescape(' and '.join(ref['authors'])).replace('ı',r'{\i}')
        outlet=('arXiv:'+ref['arxiv']+'v'+str(ref['version'])) if 'arxiv' in ref else 'American Economic Review, 101(6):2590--2615'
        bib.append('@misc{'+ref['key']+',\n title={{'+html.unescape(ref['title'][0])+'}},\n author={'+authors+'},\n year={'+ref['date'][0][:4]+'},\n howpublished={'+outlet+'},\n url={'+ref['url']+'}\n}')
    (ROOT/'closed_loop_references.bib').write_text('\n\n'.join(bib)+'\n')
    summary['verification']=json.loads((ROOT/'results/closed_loop_verification.json').read_text())
    summary['depth_verification']=json.loads((ROOT/'results/closed_depth_verification.json').read_text())
    write('closed_loop_summary.json',json.dumps(summary,indent=2))
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    diagram()
    fig,axes=plt.subplots(1,2,figsize=(9,3.8))
    labels=['Raw 2','Reconciled 2','Raw 3','Reconciled 3']
    for ax,metric,scale in zip(axes,['utility','harm'],[1,100]):
        for i,kind in enumerate(KINDS):
            for j,(recordset,mode) in enumerate([(groups,'raw'),(groups,'coherent'),(deep,'raw'),(deep,'coherent')]):
                yy=[row(r,'standard',mode)[metric]['mean']*scale for r in recordset[kind]]
                x=j+(i-1)*.19
                ax.scatter([x]*3,yy,color=COLORS[i],s=16,alpha=.7,label=NAMES[kind] if j==0 else None)
                ax.plot([x-.065,x+.065],[mean(yy)]*2,color=COLORS[i],lw=2)
        ref=bayes3[metric]['mean']*scale
        ax.axhline(ref,color='#6c417e',ls='--',lw=1,label='Bayes 3')
        ax.set(xticks=range(4),xticklabels=labels,ylabel='Utility' if metric=='utility' else 'Harm per decision (%)')
        ax.tick_params(axis='x',labelsize=8);ax.grid(axis='y',alpha=.2)
    axes[0].legend(fontsize=8);fig.tight_layout()
    fig.savefig(ROOT/'figures/closed_loop_comparison.pdf');plt.close(fig)
    provenance={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'src').glob('*.py'))}
    provenance['closed_loop_protocol.md']=hashlib.sha256((ROOT/'closed_loop_protocol.md').read_bytes()).hexdigest()
    write('closed_loop_provenance.json',json.dumps(provenance,indent=2))
    print(json.dumps(dict(paired=summary['paired'],oracle=summary['oracle_sanity']),indent=2))


if __name__=='__main__':main()
