"""Build tables and figures from recorded experiments, never from hand-entered scores."""
import hashlib, html, json, pathlib, platform, re, statistics, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=pathlib.Path(__file__).resolve().parents[1]
NAMES={'ridge':'Full-prefix ridge','ridge_window':'Revocable-window ridge','delta':'Gated-delta control','gru':'GRU','transformer':'Transformer'}
def tex(s):
    s=html.unescape(str(s))
    return s.replace('&',r'\&').replace('_',r'\_').replace('%',r'\%')
def main():
    runs=[json.loads(p.read_text()) for p in (ROOT/'results').glob('*_n1200_*.json')]
    assert len(runs)==15, f'Expected 15 runs, found {len(runs)}'
    assert all(np.isfinite(r['test_bpb']) for r in runs)
    groups={m:sorted([r for r in runs if r['args']['kind']==m],key=lambda r:r['args']['seed']) for m in NAMES}
    assert all([r['args']['seed'] for r in rows]==[0,1,2] for rows in groups.values())
    summary=[]; lines=[]
    for m,rows in groups.items():
        record=dict(model=m,parameters=rows[0]['parameters'],test_mean=statistics.mean(r['test_bpb'] for r in rows),test_sd=statistics.stdev(r['test_bpb'] for r in rows),validation_mean=statistics.mean(r['validation_bpb'] for r in rows),training_seconds_mean=statistics.mean(r['training_seconds'] for r in rows))
        summary.append(record)
        lines.append(f"{NAMES[m]} & {record['parameters']:,} & {record['validation_mean']:.3f} & {record['test_mean']:.3f} $\\pm$ {record['test_sd']:.3f} & {record['training_seconds_mean']:.1f} \\\\")
    (ROOT/'results/lm_table.tex').write_text('\n'.join(lines)+'\n')
    (ROOT/'results/lm_runs.tex').write_text('\n'.join(f"{NAMES[r['args']['kind']]} & {r['args']['seed']} & {r['best_step']} & {r['validation_bpb']:.4f} & {r['test_bpb']:.4f} \\\\" for m in NAMES for r in groups[m])+'\n')
    relational=json.loads((ROOT/'results/relational.json').read_text()); care=relational['summary']
    scenarios=list(dict.fromkeys(r['scenario'] for r in care))
    out=[]
    for scenario in scenarios:
        rows=[next(r for r in care if r['scenario']==scenario and r['model']==m) for m in ['ledger','append','delta','lookup']]
        out.append(tex(scenario.replace('_',' '))+' & '+' & '.join(f"{100*r['wrong']:.2f}" for r in rows)+r' \\')
    (ROOT/'results/care_table.tex').write_text('\n'.join(out)+'\n')
    contrasts={m:[groups[m][i]['test_bpb']-groups['ridge'][i]['test_bpb'] for i in range(3)] for m in ['ridge_window','delta','gru','transformer']}
    ngram=json.loads((ROOT/'results/ngram.json').read_text())
    summary_dict=dict(language=summary,paired_test_differences_vs_full_ridge=contrasts,ngram=ngram,max_rebuild_error=max(r['max_rebuild_error'] for r in relational['episodes']),revoked_actions=sum(r['revoked_actions'] for r in relational['episodes']))
    (ROOT/'results/summary.json').write_text(json.dumps(summary_dict,indent=2))
    macros=[r'\newcommand{\NumRuns}{15}',r'\newcommand{\TokensPerRun}{921,600}',
            r'\newcommand{\NgramBPB}{'+f"{ngram['test_bpb']:.3f}"+'}',r'\newcommand{\NgramOrder}{'+str(ngram['best']['order'])+'}',
            r'\newcommand{\NgramAlpha}{'+str(ngram['best']['alpha'])+'}',
            r'\newcommand{\MaxRebuildError}{'+f"{summary_dict['max_rebuild_error']:.2g}"+'}']
    for r in summary:
        key={'ridge':'Ridge','ridge_window':'Window','delta':'Delta','gru':'GRU','transformer':'Transformer'}[r['model']]
        macros.append('\\newcommand{\\'+key+'BPB}{'+f"{r['test_mean']:.3f}"+'}')
    (ROOT/'results/macros.tex').write_text('\n'.join(macros))
    fig,ax=plt.subplots(figsize=(7.2,3.8))
    for m,rows in groups.items():
        curves=np.array([[x['validation_bpb'] for x in r['curve']] for r in rows]); steps=[x['step'] for x in rows[0]['curve']]
        ax.plot(steps,curves.mean(0),label=NAMES[m]); ax.fill_between(steps,curves.mean(0)-curves.std(0,ddof=1),curves.mean(0)+curves.std(0,ddof=1),alpha=.13)
    ax.set(xlabel='Optimizer updates',ylabel='Validation bits per byte'); ax.legend(fontsize=8); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(ROOT/'figures/learning.pdf'); plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(8,3.4))
    for m in ['ledger','append','delta','lookup']:
        rows=[next(r for r in care if r['scenario']==s and r['model']==m) for s in scenarios[:3]]
        axs[0].plot([8,16,32],[100*r['wrong'] for r in rows],marker='o',label=m)
        axs[1].plot([8,16,32],[100*r['edit_wrong'] for r in rows],marker='o',label=m)
    axs[0].set(xlabel='Recipients (key dimension 16)',ylabel='Wrong active preferences (%)'); axs[1].set(xlabel='Recipients (key dimension 16)',ylabel='Wrong just-revised preference (%)')
    for ax in axs: ax.grid(alpha=.2)
    axs[0].legend(fontsize=8); fig.tight_layout(); fig.savefig(ROOT/'figures/capacity.pdf'); plt.close(fig)
    manifest=json.loads((ROOT/'sources/manifest.json').read_text()); refs=[]
    for r in manifest:
        body=(ROOT/'sources'/f"{r['key']}.txt").read_text(); version=re.search(r'arXiv:\s*'+re.escape(r['arxiv'])+r'v(\d+)',body)
        r['pdf_version']=int(version.group(1)) if version else None
        year='2026' if r['key']=='mesanet' else r['date'][0][:4]
        refs.append('@misc{'+r['key']+',\n  title={'+tex(r['title'][0])+'},\n  author={'+tex(' and '.join(r['authors']))+'},\n  year={'+year+'},\n  howpublished={arXiv:'+r['arxiv']+('v'+str(r['pdf_version']) if r['pdf_version'] else '')+'},\n  url={'+r['url']+'}\n}')
    (ROOT/'references.bib').write_text('\n\n'.join(refs)); (ROOT/'sources/manifest.json').write_text(json.dumps(manifest,indent=2))
    provenance=dict(python=platform.python_version(),platform=platform.platform(),rebis_commit=subprocess.check_output(['git','-C','/home/facu/code/rebis','rev-parse','HEAD'],text=True).strip(),files={})
    for path in sorted((ROOT/'src').glob('*.py')): provenance['files'][str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    for name in ['dialectic','assurance']:
        path=pathlib.Path('/home/facu/code/rebis/src/std')/(name+'.rebis'); provenance['files'][str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
    (ROOT/'results/provenance.json').write_text(json.dumps(provenance,indent=2)); print(json.dumps(summary_dict,indent=2))
if __name__=='__main__': main()
