"""Primary sources for proper scoring and observation-driven mediation."""
import concurrent.futures,json
from fetch_scope import fetch,ROOT
PAPERS=[
 dict(key='proper',title='Strictly Proper Scoring Rules, Prediction, and Estimation',authors='Tilmann Gneiting and Adrian E. Raftery',year=2007,
      url='https://doi.org/10.1198/016214506000001437',pdf_url='https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf',version_note='JASA article PDF from author site'),
 dict(key='bayessequence',title='Convergence and Loss Bounds for {Bayesian} Sequence Prediction',authors='Marcus Hutter',year=2003,
      url='https://www.hutter1.net/ai/spupper.htm',pdf_url='https://www.hutter1.net/ai/spupper.pdf',version_note='Article PDF from author site'),
 dict(key='softbayes',title='{Soft-Bayes}: Prod for Mixtures of Experts with Log-Loss',authors='Laurent Orseau and Tor Lattimore and Shane Legg',year=2017,
      url='https://proceedings.mlr.press/v76/orseau17a.html',pdf_url='https://proceedings.mlr.press/v76/orseau17a/orseau17a.pdf',version_note='ALT 2017 proceedings PDF')]
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(fetch,PAPERS))
    (ROOT/'sources/mediation_manifest.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
