"""Fetch independent primary sources and a pinned public text corpus."""
import concurrent.futures, hashlib, json, pathlib, subprocess, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1]
PAPERS = {
 'attention':'1706.03762', 'gru':'1406.1078', 'linear':'2006.16236',
 'mesa':'2309.05858', 'mesanet':'2506.05233', 'longhorn':'2407.14207',
 'delta':'2406.06484', 'gated_delta':'2412.06464', 'mamba2':'2405.21060',
 'titans':'2501.00663', 'cirl':'1606.03137', 'offswitch':'1611.08219',
 'deletion':'2210.08911', 'deletion_attacks':'2202.03460'}
def get(url):
 return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Rebis research reproducibility'}),timeout=90).read()
def fetch(item):
 key, aid = item
 try:
  pdf=get('https://arxiv.org/pdf/'+aid)
  if not pdf.startswith(b'%PDF'): raise ValueError('Not a PDF')
  path=ROOT/'sources'/f'{key}.pdf'; path.write_bytes(pdf)
  subprocess.run(['pdftotext','-layout',str(path),str(path.with_suffix('.txt'))],check=True)
  html=get('https://arxiv.org/abs/'+aid); path.with_suffix('.html').write_bytes(html)
  import re
  def meta(name): return re.findall(r'<meta name="'+name+r'" content="([^"]+)"',html.decode())
  return dict(key=key,arxiv=aid,url='https://arxiv.org/abs/'+aid,sha256=hashlib.sha256(pdf).hexdigest(),title=meta('citation_title'),authors=meta('citation_author'),date=meta('citation_date'))
 except Exception as e: return dict(key=key,error=str(e))
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  rows=list(pool.map(fetch,PAPERS.items()))
 (ROOT/'sources/manifest.json').write_text(json.dumps(rows,indent=2))
 print(json.dumps(rows,indent=2),flush=True)
 commit=json.loads(get('https://api.github.com/repos/karpathy/char-rnn/commits/master'))['sha']
 url=f'https://raw.githubusercontent.com/karpathy/char-rnn/{commit}/data/tinyshakespeare/input.txt'
 data=get(url); (ROOT/'data/shakespeare.txt').write_bytes(data)
 metadata=dict(url=url,commit=commit,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),split='contiguous 80/10/10 percent by bytes',source='Karpathy char-rnn tinyshakespeare; Shakespeare source text is public domain')
 (ROOT/'data/manifest.json').write_text(json.dumps(metadata,indent=2)); print(metadata)
