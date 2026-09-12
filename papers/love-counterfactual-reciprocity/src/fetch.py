"""Independent, version-recorded primary-source retrieval and official corpus."""
import concurrent.futures, hashlib, json, pathlib, re, subprocess, urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
PAPERS=dict(attention='1706.03762',gru='1406.1078',minimal='2410.01201',scan='1709.04057',
 qrnn='1611.01576',sru='1709.02755',negative='2411.12537',oscillators='2010.00951',
 theorymind='1802.07740',cirl='1606.03137',offswitch='1611.08219',inequity='1803.08884',
 wikitext='1609.07843',gateddelta='2412.06464',ssd='2405.21060',
 mamba3='2603.15569',deltaproduct='2502.10297')
PROTECTION_PAPERS=dict(longhorn='2407.14207',miras='2504.13173',
 titans='2501.00663',deltanet='2406.06484')
EVIDENCE_PAPERS=dict(aaren='2405.13956',rwkv='2305.13048',
 ltt='2110.01052',bernstein='0907.3740')
def get(url):
 return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Rebis independent research'}),timeout=90).read()
def source(item):
 key,aid=item
 try:
  data=get('https://arxiv.org/pdf/'+aid)
  if not data.startswith(b'%PDF'): raise ValueError('Non-PDF response')
  path=ROOT/'sources'/f'{key}.pdf'; path.write_bytes(data)
  subprocess.run(['pdftotext','-layout',str(path),str(path.with_suffix('.txt'))],check=True)
  body=path.with_suffix('.txt').read_text(); version=re.search(r'arXiv:\s*'+re.escape(aid)+r'v(\d+)',body)
  html=get('https://arxiv.org/abs/'+aid); path.with_suffix('.html').write_bytes(html)
  def meta(name): return re.findall(r'<meta name="'+name+r'" content="([^"]+)"',html.decode())
  return dict(key=key,arxiv=aid,version=int(version.group(1)) if version else None,title=meta('citation_title'),authors=meta('citation_author'),date=meta('citation_date'),url='https://arxiv.org/abs/'+aid,sha256=hashlib.sha256(data).hexdigest())
 except Exception as e: return dict(key=key,error=str(e))
def corpus():
 import pyarrow.parquet as pq
 manifest_path=ROOT/'data/manifest.json'
 revision=json.loads(manifest_path.read_text())['revision'] if manifest_path.exists() else json.loads(get('https://huggingface.co/api/datasets/Salesforce/wikitext'))['sha']
 rows=[]
 for split in ['train','validation','test']:
  url=f'https://huggingface.co/datasets/Salesforce/wikitext/resolve/{revision}/wikitext-2-raw-v1/{split}-00000-of-00001.parquet'
  path=ROOT/'data'/f'{split}.parquet'; data=get(url); path.write_bytes(data)
  lines=pq.read_table(path)['text'].to_pylist()
  # One added newline between dataset rows, including originally empty rows.
  text='\n'.join(lines).encode('utf-8'); (ROOT/'data'/f'{split}.bin').write_bytes(text)
  rows.append(dict(split=split,url=url,rows=len(lines),bytes=len(text),parquet_sha256=hashlib.sha256(data).hexdigest(),bytes_sha256=hashlib.sha256(text).hexdigest()))
 result=dict(dataset='Salesforce/wikitext/wikitext-2-raw-v1',revision=revision,license='CC BY-SA 3.0',attribution='WikiText: Stephen Merity, Caiming Xiong, James Bradbury, Richard Socher; source Wikipedia contributors',transformation='Join text rows with one newline, encode UTF-8. Official splits unchanged.',splits=rows)
 manifest_path.write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser()
 modes=parser.add_mutually_exclusive_group()
 modes.add_argument('--protection-only',action='store_true')
 modes.add_argument('--evidence-only',action='store_true')
 args=parser.parse_args()
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  selected=EVIDENCE_PAPERS if args.evidence_only else (PROTECTION_PAPERS if args.protection_only else PAPERS)
  rows=list(pool.map(source,selected.items()))
 manifest='evidence_manifest.json' if args.evidence_only else ('protection_manifest.json' if args.protection_only else 'manifest.json')
 (ROOT/'sources'/manifest).write_text(json.dumps(rows,indent=2)); print(json.dumps(rows,indent=2),flush=True)
 if not (args.protection_only or args.evidence_only): corpus()
