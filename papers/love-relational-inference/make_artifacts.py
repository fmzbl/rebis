"""Generate publication tables and figures directly from recorded measurements."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
LABELS=dict(selfish='Inaction',mirror='Own preference',latest='Latest report',myopic='Myopic filter',
            care='Informed care',dual_care='Dual interpretation',known_model='Known model',oracle='State oracle',
            product='Positive evidence',average='Matched average',gru='GRU',transformer='Transformer')


def main():
    care=json.loads((ROOT/'care_results.json').read_text())
    seq=json.loads((ROOT/'sequence_results.json').read_text())
    lines=[]
    lines += [r'\begin{table}[htbp]\centering\small',
              r'\begin{tabular}{lrrr}\toprule',
              r'Policy & Matched & Rapid change & Misleading\\\midrule']
    for m in ['selfish','mirror','latest','myopic','care','dual_care','known_model','oracle']:
        values=[care['summary'][s][m] for s in ['matched','rapid_change','misleading']]
        lines.append(LABELS[m]+' & '+' & '.join("$"+f"{v['mean']:.3f}\\pm{v['ci95_half']:.3f}$" for v in values)+r'\\')
    lines += [r'\bottomrule\end{tabular}',
              r'\caption{Simulated joint welfare per episode (higher is better). Mean and 95\% Student-$t$ half-width over 30 episode seeds, conditional on one learned preference filter. Each policy receives the same histories, resources, permissions, and potential replies.}\label{tab:care}\end{table}']
    (ROOT/'care_table.tex').write_text('\n'.join(lines)+'\n')
    lines=[r'\begin{table}[htbp]\centering\small',
           r'\begin{tabular}{lrrr}\toprule',
           r'Model & Parameters & Validation BPB & Test BPB\\\midrule']
    for m in ['product','average','gru','transformer']:
        v=seq['summary'][m];params=next(r['parameters'] for r in seq['runs'] if r['method']==m)
        lines.append(LABELS[m]+f' & {params:,} & '+ ' & '.join("$"+f"{v[s]['mean']:.3f}\\pm{v[s]['ci95_half']:.3f}$" for s in ['validation','test'])+r'\\')
    lines += [r'\bottomrule\end{tabular}',
              r'\caption{Whole-model byte prediction on disjoint Rebis files. BPB is bits per byte; lower is better. Uncertainty is the 95\% Student-$t$ interval half-width across three training seeds. All models train for 800 updates on identical windows per seed.}\label{tab:sequence}\end{table}']
    (ROOT/'sequence_table.tex').write_text('\n'.join(lines)+'\n')
    pairs={}
    for a,b in [('product','average'),('product','gru'),('product','transformer')]:
        av={r['seed']:r['test']['bits_per_byte'] for r in seq['runs'] if r['method']==a}
        bv={r['seed']:r['test']['bits_per_byte'] for r in seq['runs'] if r['method']==b}
        d=np.array([av[k]-bv[k] for k in sorted(av)])
        pairs[a+'-'+b]=dict(mean=float(d.mean()),ci95_half=float(t.ppf(.975,2)*d.std(ddof=1)/np.sqrt(3)),differences=d.tolist())
    care_pairs={}
    for s in care['summary']:
        care_pairs[s]={}
        for a,b in [('care','myopic'),('dual_care','care')]:
            av={r['seed']:r['welfare'] for r in care['rows'] if r['scenario']==s and r['method']==a}
            bv={r['seed']:r['welfare'] for r in care['rows'] if r['scenario']==s and r['method']==b}
            d=np.array([av[k]-bv[k] for k in sorted(av)])
            care_pairs[s][a+'-'+b]=dict(mean=float(d.mean()),ci95_half=float(t.ppf(.975,29)*d.std(ddof=1)/np.sqrt(30)))
    (ROOT/'comparisons.json').write_text(json.dumps(dict(sequence=pairs,care=care_pairs),indent=2)+'\n')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'pdf.fonttype':42,'savefig.bbox':'tight'})
    fig,axes=plt.subplots(1,3,figsize=(11,3.8),sharey=True)
    methods=['myopic','care','dual_care','known_model']
    colors=['#707b85','#156d82','#b77327','#55457a']
    for ax,scenario,title in zip(axes,['matched','rapid_change','misleading'],['Matched reports','Rapid preference change','Misleading reports']):
        means=[care['summary'][scenario][m]['mean'] for m in methods]
        ci=[care['summary'][scenario][m]['ci95_half'] for m in methods]
        ax.bar(range(4),means,yerr=ci,color=colors,capsize=3)
        ax.axhline(0,color='#303030',lw=.7);ax.set_xticks(range(4),['Myopic','Care','Dual','Known'],rotation=30)
        ax.set_title(title);ax.set_ylim(-.62,.47);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    axes[0].set_ylabel('Joint welfare per episode')
    fig.tight_layout();fig.savefig(ROOT/'care_results.pdf');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,3.8))
    methods=['product','average','gru','transformer']
    colors=['#156d82','#b77327','#55457a','#707b85']
    for i,(m,c) in enumerate(zip(methods,colors)):
        records=sorted([r for r in seq['runs'] if r['method']==m],key=lambda r:r['seed'])
        vals=[r['test']['bits_per_byte'] for r in records];v=seq['summary'][m]['test']
        axes[0].errorbar(i,v['mean'],yerr=v['ci95_half'],color=c,fmt='o',capsize=4)
        axes[0].scatter(np.arange(3)*.055+i-.055,vals,s=17,color=c,alpha=.55)
        steps=[x['step'] for x in records[0]['history']]
        losses=np.mean([[x['nll']/np.log(2) for x in r['history']] for r in records],axis=0)
        axes[1].plot(steps,losses,label=LABELS[m],color=c)
    axes[0].set_xticks(range(4),['Evidence','Average','GRU','Transformer'],rotation=15)
    axes[0].set_ylabel('Test bits per byte');axes[0].grid(axis='y',alpha=.2)
    axes[1].set_xlabel('Optimizer updates');axes[1].set_ylabel('Training minibatch bits per byte')
    axes[1].legend(frameon=False,fontsize=8);axes[1].grid(alpha=.15)
    fig.tight_layout();fig.savefig(ROOT/'sequence_results.pdf');plt.close(fig)
    print(json.dumps(dict(sequence=pairs,care=care_pairs),indent=2))


if __name__=='__main__':main()
