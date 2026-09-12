"""Retrieve direct antecedents and the exact-deletion research boundary."""
import concurrent.futures,hashlib,json,pathlib,subprocess
from fetch import source,get
ROOT=pathlib.Path(__file__).resolve().parents[1]


if __name__=='__main__':
    # Versions inspected in this investigation; don't silently fetch future revisions.
    items=dict(kla='2602.10743v2',mesanet='2506.05233v2',exactdelete='1907.05012v2')
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(source,items.items()))
    assert all('error' not in r for r in rows),rows
    for row in rows:
        aid,version=row['arxiv'].rsplit('v',1)
        row['arxiv']=aid;row['version']=int(version)
    official=[('linearattention','Transformers are RNNs: Fast Autoregressive Transformers with Linear Attention',
               ['Katharopoulos, Angelos','Vyas, Apoorv','Pappas, Nikolaos','Fleuret, Francois'],2020,
               'https://proceedings.mlr.press/v119/katharopoulos20a/katharopoulos20a.pdf'),
              ('truedelete','Forget Unlearning: Towards True Data-Deletion in Machine Learning',
               ['Chourasia, Rishav','Shah, Neil'],2023,
               'https://proceedings.mlr.press/v202/chourasia23a/chourasia23a.pdf')]
    for key,title,authors,year,url in official:
        data=get(url);assert data.startswith(b'%PDF')
        p=ROOT/'sources'/(key+'.pdf');p.write_bytes(data)
        subprocess.run(['pdftotext','-layout',str(p),str(p.with_suffix('.txt'))],check=True)
        rows.append(dict(key=key,title=[title],authors=authors,date=[str(year)],url=url,
                         sha256=hashlib.sha256(data).hexdigest()))
    (ROOT/'sources/commitment_manifest.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps(rows,indent=2))
