"""Retrieve pinned primary PDFs; reuse complete local copies when available."""
import concurrent.futures,hashlib,json,pathlib,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
PAPERS=[
 dict(key='entnet',title='Tracking the World State with Recurrent Entity Networks',
      authors='Mikael Henaff and Jason Weston and Arthur Szlam and Antoine Bordes and Yann LeCun',
      year=2017,url='https://arxiv.org/abs/1612.03969v3',
      pdf_url='https://arxiv.org/pdf/1612.03969v3',version_note='arXiv v3; ICLR 2017'),
 dict(key='rims',title='Recurrent Independent Mechanisms',
      authors='Anirudh Goyal and Alex Lamb and Jordan Hoffmann and Shagun Sodhani and Sergey Levine and Yoshua Bengio and Bernhard Sch{\\"o}lkopf',
      year=2020,url='https://arxiv.org/abs/1909.10893v6',
      pdf_url='https://arxiv.org/pdf/1909.10893v6',version_note='arXiv v6, 17 November 2020'),
 dict(key='alphaedit',title='{AlphaEdit}: Null-Space Constrained Knowledge Editing for Language Models',
      authors='Junfeng Fang and Houcheng Jiang and Kun Wang and Yunshan Ma and Jie Shi and Xiang Wang and Xiangnan He and Tat-Seng Chua',
      year=2025,url='https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html',
      pdf_url='https://proceedings.iclr.cc/paper_files/paper/2025/file/29c8c615b3187ee995029284702d3f43-Paper-Conference.pdf',
      version_note='ICLR 2025 proceedings version')]


def fetch(row):
    path=ROOT/'sources'/(row['key']+'.pdf')
    if not path.exists():
        tmp=path.with_suffix('.download')
        subprocess.run(['curl','-sS','-L','--fail','--max-time','600',row['pdf_url'],'-o',str(tmp)],check=True)
        subprocess.run(['pdfinfo',str(tmp)],check=True,stdout=subprocess.DEVNULL)
        tmp.replace(path)
    subprocess.run(['pdftotext','-layout',str(path),str(path.with_suffix('.txt'))],check=True)
    return dict(row,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),retrieved='2026-09-09')


if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(fetch,PAPERS))
    (ROOT/'sources/scope_manifest.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps(rows,indent=2))
