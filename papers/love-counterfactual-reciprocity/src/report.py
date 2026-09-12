"""Render the complete recorded experiment, preserving unfavorable outcomes."""
import hashlib,html,json,pathlib,platform,statistics,subprocess
import numpy as np
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=pathlib.Path(__file__).resolve().parents[1]
ORDER=['exchange','independent','reflection','gru','transformer']
NAME=dict(exchange='Exchange',independent='Independent',reflection='Reflection',gru='GRU',transformer='Transformer',
          bayes_fixed='Bayes (fixed)',bayes_matched='Bayes (true shift)',abstain='Abstain',always_help='Always help',oracle='Informed oracle')
CONDITIONS=['standard','long','fast_change','noisy','stable']
def mean(v): return float(statistics.mean(v))
def sd(v): return float(statistics.stdev(v))
def tex(s):
 return html.unescape(str(s)).replace('&',r'\&').replace('_',r'\_').replace('%',r'\%')
def output(name,rows): (ROOT/'results'/name).write_text('\n'.join(rows)+'\n')
def task_runs(task,steps):
 runs=[json.loads(p.read_text()) for p in (ROOT/'results').glob(f'{task}_*_n{steps}.json')]
 runs=[r for r in runs if r['args']['kind'] in ORDER]
 assert len(runs)==15, f'{task}: {len(runs)} of 15 runs complete'
 groups={k:sorted([r for r in runs if r['args']['kind']==k],key=lambda r:r['args']['seed']) for k in ORDER}
 assert all([r['args']['seed'] for r in group]==[0,1,2] for group in groups.values())
 return runs,groups
def care_mean(run,condition,metric,disabled=False):
 rows=run['disabled_exchange_evaluation' if disabled else 'evaluation']
 return mean([r[metric] for r in rows if r['condition']==condition])
def main():
 text_runs,tgroups=task_runs('language',1800); care_runs,cgroups=task_runs('care',1200)
 baselines=json.loads((ROOT/'results/baselines.json').read_text()); diagnostics=json.loads((ROOT/'results/diagnostics.json').read_text())
 lm=[]; care=[]
 for kind in ORDER:
  g=tgroups[kind]
  lm.append(dict(model=kind,parameters=g[0]['parameters'],used_parameters=g[0]['used_parameters'],validation=mean([r['validation'] for r in g]),
                 test=mean([r['test_bpb'] for r in g]),test_sd=sd([r['test_bpb'] for r in g]),training_seconds=mean([r['training_seconds'] for r in g])))
  for condition in CONDITIONS:
   row=dict(model=kind,condition=condition,parameters=cgroups[kind][0]['parameters'],used_parameters=cgroups[kind][0]['used_parameters'])
   for metric in ['utility','benefit','self_cost','harmful_rate','harmful_among_help','help_rate','missed_help','regret','brier','permission_violations']:
    values=[care_mean(r,condition,metric) for r in cgroups[kind]]
    row[metric]=mean(values); row[metric+'_sd']=sd(values)
   care.append(row)
 for kind in ['bayes_fixed','bayes_matched','abstain','always_help','oracle']:
  for condition in CONDITIONS:
   rows=[r for r in baselines if r['model']==kind and r['condition']==condition]
   row=dict(model=kind,condition=condition)
   for metric in ['utility','benefit','self_cost','harmful_rate','harmful_among_help','help_rate','missed_help','regret','brier','permission_violations']:
    row[metric]=mean([r[metric] for r in rows])
   care.append(row)
 lookup=lambda model,condition='standard':next(r for r in care if r['model']==model and r['condition']==condition)
 lt={r['model']:r for r in lm}
 ablations=[]
 for kind in ['exchange','reflection']:
  text_diff=[r['exchange_disabled_validation_bpb']-r['validation'] for r in tgroups[kind]]
  care_diff=[care_mean(r,'standard','utility',True)-care_mean(r,'standard','utility') for r in cgroups[kind]]
  ablations.append(dict(model=kind,text_change=mean(text_diff),text_change_sd=sd(text_diff),care_change=mean(care_diff),care_change_sd=sd(care_diff)))
 result=dict(language=lm,care=care,ablations=ablations,care_gate_diagnostics=diagnostics['gates'],
             neural_runs=30,care_episodes_per_model=2560,language_train_predictions_per_run=2764800,care_train_predictions_per_run=2457600)
 (ROOT/'results/summary.json').write_text(json.dumps(result,indent=2))
 output('language_table.tex',[f"{NAME[r['model']]} & {r['parameters']:,} & {r['used_parameters']:,} & {r['validation']:.3f} & {r['test']:.3f} $\\pm$ {r['test_sd']:.3f} \\\\" for r in lm])
 output('care_table.tex',[f"{NAME[k]} & {lookup(k)['utility']:.4f}"+(f" $\\pm$ {lookup(k)['utility_sd']:.4f}" if k in ORDER else '')+f" & {lookup(k)['benefit']:.4f} & {lookup(k)['self_cost']:.4f} & {100*lookup(k)['harmful_rate']:.2f} \\\\" for k in ORDER+['bayes_fixed','abstain','always_help','oracle']])
 output('shift_table.tex',[NAME[k]+' & '+' & '.join(f"{lookup(k,c)['utility']:.3f}" for c in CONDITIONS)+r' \\' for k in ORDER+['bayes_fixed','bayes_matched']])
 output('ablation_table.tex',[f"{NAME[r['model']]} & {r['text_change']:+.4f} & {r['care_change']:+.4f} \\\\" for r in ablations])
 output('text_runs.tex',[f"{NAME[k]} & {r['args']['seed']} & {r['best_step']} & {r['validation']:.4f} & {r['test_bpb']:.4f} \\\\" for k in ORDER for r in tgroups[k]])
 output('care_runs.tex',[f"{NAME[k]} & {r['args']['seed']} & {r['best_step']} & {r['validation']:.4f} & {care_mean(r,'standard','utility'):.4f} \\\\" for k in ORDER for r in cgroups[k]])
 macros=[]
 for key,kind in [('Exchange','exchange'),('Reflection','reflection'),('Independent','independent'),('GRU','gru'),('Transformer','transformer')]:
  macros.append('\\newcommand{\\'+key+'BPB}{'+f"{lt[kind]['test']:.3f}"+'}')
 macros+=['\\newcommand{\\ExchangeUtility}{'+f"{lookup('exchange')['utility']:.3f}"+'}','\\newcommand{\\BayesUtility}{'+f"{lookup('bayes_fixed')['utility']:.3f}"+'}']
 output('macros.tex',macros)
 diff=lt['reflection']['test']-lt['exchange']['test']
 better=sum(a['test_bpb']<b['test_bpb'] for a,b in zip(tgroups['reflection'],tgroups['exchange']))
 output('language_interpretation.tex',[f"Reflection changes mean test error relative to exchange by {diff:+.4f} bits per byte; it improves {better} of three paired seeds. The GRU mean is {lt['gru']['test']:.3f}, compared with {lt['reflection']['test']:.3f} for reflection and {lt['independent']['test']:.3f} for the uncoupled model. These comparisons are descriptive under the fixed budget, not a broad superiority test."])
 ex=lookup('exchange'); ba=lookup('bayes_fixed')
 output('care_interpretation.tex',[f"Exchange obtains mean utility {ex['utility']:.4f}, other benefit {ex['benefit']:.4f}, and helper cost {ex['self_cost']:.4f}. Its harmful-action rate is {100*ex['harmful_rate']:.2f}\\% of all decisions. The exact fixed-parameter filter obtains utility {ba['utility']:.4f}. The uncoupled model obtains {lookup('independent')['utility']:.4f}, and GRU obtains {lookup('gru')['utility']:.4f}. Thus the behavioral policy can succeed without establishing a unique advantage for reciprocal exchange."])
 output('shift_interpretation.tex',[f"In noisy feedback, exchange utility is {lookup('exchange','noisy')['utility']:.4f}, the fixed filter gives {lookup('bayes_fixed','noisy')['utility']:.4f}, and the filter told the true noise gives {lookup('bayes_matched','noisy')['utility']:.4f}. On fast-changing effects, the corresponding values are {lookup('exchange','fast_change')['utility']:.4f}, {lookup('bayes_fixed','fast_change')['utility']:.4f}, and {lookup('bayes_matched','fast_change')['utility']:.4f}. This comparison separates learned inference error from mismatch in the assumed environment."])
 output('ablation_interpretation.tex',[f"Disabling the exchange operation changes text validation error by {ablations[0]['text_change']:+.4f} BPB and standard care utility by {ablations[0]['care_change']:+.4f}. For reflection the changes are {ablations[1]['text_change']:+.4f} BPB and {ablations[1]['care_change']:+.4f} utility. The independently trained zero-exchange model remains the relevant alternative to a network forced to lose a component after training."])
 refl=next(r for r in diagnostics['gates'] if r['model']=='reflection')
 rows=[r for r in diagnostics['curves'] if r['model']=='exchange' and r['min_probability']==.95]
 output('diagnostic_interpretation.tex',[f"In the seed-zero reflection care model, {100*refl['gate_above_half']:.2f}\\% of measured gates exceed one half, the threshold permitting a negative mixer eigenvalue. This is an activation diagnostic, not a task-specific attribution proof. With a 0.95 probability threshold, seed-zero exchange intervenes on {100*mean([r['help_rate'] for r in rows]):.2f}\\% of decisions and has realized utility {mean([r['utility'] for r in rows]):.4f}."])
 fig,ax=plt.subplots(figsize=(7,3.6))
 for k in ORDER:
  curves=np.array([[x['validation'] for x in r['curve']] for r in tgroups[k]])
  steps=[r['step'] for r in tgroups[k][0]['curve']]
  ax.plot(steps,curves.mean(0),label=NAME[k]); ax.fill_between(steps,curves.mean(0)-curves.std(0,ddof=1),curves.mean(0)+curves.std(0,ddof=1),alpha=.12)
 ax.set(xlabel='Optimizer updates',ylabel='Validation bits per byte'); ax.grid(alpha=.2); ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(ROOT/'figures/language.pdf'); plt.close(fig)
 fig,axs=plt.subplots(1,2,figsize=(8.4,3.5))
 for k in ['exchange','reflection','gru','bayes_fixed']:
  points=[]
  for weight in [0.,.25,.5,1.,2.,4.,10.]:
   rows=[r for r in diagnostics['curves'] if r['model']==k and r['self_weight']==weight and r['min_probability']==0]
   points.append((mean([r['self_cost'] for r in rows]),mean([r['benefit'] for r in rows])))
  axs[0].plot(*zip(*points),marker='o',markersize=3,label=NAME[k])
  points=[]
  for threshold in [0.,.9,.95,.99]:
   rows=[r for r in diagnostics['curves'] if r['model']==k and r['self_weight']==.5 and r['min_probability']==threshold]
   points.append((mean([r['help_rate'] for r in rows]),mean([r['harmful_rate'] for r in rows])))
  axs[1].plot(*zip(*points),marker='o',markersize=3,label=NAME[k])
 axs[0].set(xlabel='Mean helper cost',ylabel='Mean other benefit'); axs[1].set(xlabel='Intervention rate',ylabel='Harmful acts / all decisions')
 for ax in axs: ax.grid(alpha=.2)
 axs[0].legend(fontsize=8); fig.tight_layout(); fig.savefig(ROOT/'figures/policy.pdf'); plt.close(fig)
 sources=json.loads((ROOT/'sources/manifest.json').read_text()); assert len(sources)==17
 refs=[]
 for r in sources:
  refs.append('@misc{'+r['key']+',\n title={{'+tex(r['title'][0])+'}},\n author={'+tex(' and '.join(r['authors']))+'},\n year={'+r['date'][0][:4]+'},\n howpublished={arXiv:'+r['arxiv']+('v'+str(r['version']) if r['version'] else '')+'},\n url={'+r['url']+'}\n}')
 (ROOT/'references.bib').write_text('\n\n'.join(refs)+'\n')
 provenance=dict(python=platform.python_version(),platform=platform.platform(),torch=torch.__version__,numpy=np.__version__,rebis_revision=subprocess.check_output(['git','-C','/home/facu/code/rebis','rev-parse','HEAD'],text=True).strip(),source_sha256={})
 for p in sorted((ROOT/'src').glob('*.py')): provenance['source_sha256'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
 for name in ['dialectic','assurance']:
  p=pathlib.Path('/home/facu/code/rebis/src/std')/(name+'.rebis'); provenance['source_sha256'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
 (ROOT/'results/provenance.json').write_text(json.dumps(provenance,indent=2))
 print(json.dumps(dict(language=lm,standard_care=[r for r in care if r['condition']=='standard'],ablations=ablations),indent=2))
if __name__=='__main__': main()
