"""Retrieve the four primary sources for the closed-loop continuation."""
import concurrent.futures
import hashlib
import json
import pathlib
import subprocess
from fetch import source,get

ROOT=pathlib.Path(__file__).resolve().parents[1]
if __name__=='__main__':
    papers=dict(dreamer='1912.01603',dagger='1011.0686',preferenceekf='2609.04066')
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(source,papers.items()))
    assert all('error' not in r for r in rows),rows
    url='https://web.stanford.edu/~gentzkow/research/BayesianPersuasion.pdf'
    data=get(url);assert data.startswith(b'%PDF')
    path=ROOT/'sources/bayesplausibility.pdf';path.write_bytes(data)
    subprocess.run(['pdftotext','-layout',str(path),str(path.with_suffix('.txt'))],check=True)
    rows.append(dict(key='bayesplausibility',title=['Bayesian Persuasion'],
                     authors=['Kamenica, Emir','Gentzkow, Matthew'],date=['2011/10'],
                     url=url,doi='10.1257/aer.101.6.2590',sha256=hashlib.sha256(data).hexdigest()))
    (ROOT/'sources/closed_loop_manifest.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps(rows,indent=2))
