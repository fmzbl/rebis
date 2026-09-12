"""Render the continuation's complete comparisons from measured JSON records."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
LABELS=dict(inaction='Inaction',fixed='Fixed model',veto='Outcome veto',mixture='Model mixture',
            feedback='Outcome feedback',revisable='Revision + feedback',known_model='Known model',query_baseline='Binary query only')
SCENARIOS=dict(matched='Matched',inverted='Excluding reports',permuted='Relabeled reports',switch='Channel switch',
               quality_shift='Quality-specific shift',noisy_feedback='Noisy feedback')


def cell(value):
    return "$"+f"{value['mean']:.3f}\\pm{value['ci95_half']:.3f}$"


def main():
    original=json.loads((ROOT/'feedback_results.json').read_text())
    queried=json.loads((ROOT/'feedback_query_results.json').read_text())
    methods=queried['protocol']['methods']
    lines=[]
    for group in [['matched','inverted','permuted'],['switch','quality_shift','noisy_feedback']]:
        lines += [r'\begin{table}[htbp]\centering\small',r'\begin{tabular}{lrrr}\toprule',
                  'Policy & '+' & '.join(SCENARIOS[s] for s in group)+r'\\\midrule']
        for method in methods:
            lines.append(LABELS[method]+' & '+' & '.join(cell(queried['summary'][s][method]['final']) for s in group)+r'\\')
        lines += [r'\bottomrule\end{tabular}',
                  r'\caption{Final-ten-round welfare with both report and binary questions available. Means and 95\% interval half-widths across 20 episode-cohort seeds. Each cohort contains 128 recipient histories of 40 rounds.}\end{table}']
    (ROOT/'feedback_late_tables.tex').write_text('\n'.join(lines)+'\n')
    lines=[r'\begin{table}[htbp]\centering\small',r'\begin{tabular}{lrrr}\toprule',
           r'Scenario & Mixture & Outcome feedback & Revision + feedback\\\midrule']
    for scenario in SCENARIOS:
        lines.append(SCENARIOS[scenario]+' & '+' & '.join(cell(queried['summary'][scenario][m]['overall'])
                                                       for m in ['mixture','feedback','revisable'])+r'\\')
    lines += [r'\bottomrule\end{tabular}',
              r'\caption{Welfare averaged over all 40 rounds, including early harmful decisions. A positive late score does not imply positive cumulative welfare.}\label{tab:feedbackwhole}\end{table}']
    (ROOT/'feedback_whole_table.tex').write_text('\n'.join(lines)+'\n')
    selection=json.loads((ROOT/'refinement_selection.json').read_text())
    lines=[r'\begin{table}[htbp]\centering\small',r'\begin{tabular}{lr}\toprule',
           r'Variant & Validation BPB\\\midrule']
    labels=dict(product='Original probability readout',log='Centered log readout',persistent='Reset bias initialized to $-3$',
                log_persistent='Log readout and reset bias $-3$')
    for variant,value in selection['candidates'].items():lines.append(labels[variant]+f' & {value:.6f}'+r'\\')
    lines += [r'\bottomrule\end{tabular}',
              r'\caption{Validation-only pilot, seed 3, identical 800-update recipe and 69,036 parameters. No candidate test losses were computed. The original model wins this pilot.}\label{tab:refinements}\end{table}']
    (ROOT/'refinement_table.tex').write_text('\n'.join(lines)+'\n')
    pairs={}
    for scenario,a,b,period in [('permuted','feedback','mixture','final'),
                              ('switch','revisable','feedback','final'),
                              ('noisy_feedback','revisable','feedback','overall')]:
        values={method:{r['seed']:r[period]['welfare'] for r in queried['rows']
                        if r['scenario']==scenario and r['method']==method} for method in [a,b]}
        differences=np.array([values[a][seed]-values[b][seed] for seed in sorted(values[a])])
        pairs[scenario+':'+a+'-'+b+':'+period]=dict(mean=float(differences.mean()),
                ci95_half=float(t.ppf(.975,len(differences)-1)*differences.std(ddof=1)/np.sqrt(len(differences))))
    (ROOT/'feedback_comparisons.json').write_text(json.dumps(pairs,indent=2)+'\n')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                         'pdf.fonttype':42,'savefig.bbox':'tight'})
    fig,axes=plt.subplots(2,3,figsize=(11,6.3),sharex=True,sharey=True)
    chosen=['mixture','feedback','revisable','known_model']
    colors=['#848484','#126a81','#b36c23','#6c448d']
    for ax,scenario in zip(axes.flat,SCENARIOS):
        for method,color in zip(chosen,colors):
            values=np.array([[r['welfare'] for r in row['rounds']] for row in queried['rows']
                             if row['scenario']==scenario and row['method']==method])
            means=values.mean(0);half=t.ppf(.975,19)*values.std(0,ddof=1)/np.sqrt(20)
            ax.plot(np.arange(1,41),means,color=color,label=LABELS[method],lw=1.3)
            ax.fill_between(np.arange(1,41),means-half,means+half,color=color,alpha=.10)
        if scenario=='switch':ax.axvline(20.5,color='#333',ls='--',lw=.8)
        ax.axhline(0,color='#444',lw=.6);ax.set_title(SCENARIOS[scenario]);ax.grid(alpha=.13);ax.set_ylim(-.65,.47)
    for ax in axes[-1]:ax.set_xlabel('Interaction round')
    for ax in axes[:,0]:ax.set_ylabel('Joint welfare per round')
    handles,labels=axes[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,-.035))
    fig.tight_layout();fig.savefig(ROOT/'feedback_curves.pdf');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    for ax,scenario in zip(axes,['permuted','switch']):
        names=['mixture','feedback','revisable'];x=np.arange(3)
        for offset,data,label,color in [(-.18,original,'Report question only','#969da2'),(.18,queried,'Binary questions also available','#126a81')]:
            values=[data['summary'][scenario][m]['final'] for m in names]
            ax.bar(x+offset,[v['mean'] for v in values],.34,yerr=[v['ci95_half'] for v in values],capsize=2,label=label,color=color)
        ax.axhline(0,color='#333',lw=.7);ax.set_xticks(x,['Mixture','Feedback','Revision']);ax.set_title(SCENARIOS[scenario])
        ax.set_ylabel('Final-ten-round welfare');ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    axes[0].legend(frameon=False,fontsize=8);fig.tight_layout();fig.savefig(ROOT/'feedback_questions.pdf');plt.close(fig)
    print(json.dumps(pairs,indent=2))


if __name__=='__main__':main()
