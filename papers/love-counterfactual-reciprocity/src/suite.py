import concurrent.futures,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(job):
 task,kind,width,seed=job
 opts=['--steps','1800','--length','128','--batch','12'] if task=='language' else ['--steps','1200','--length','64','--batch','32']
 with (ROOT/'results'/f'log_{task}_{kind}_{seed}.txt').open('w') as out:
  p=subprocess.run([sys.executable,str(ROOT/'src/train.py'),'--task',task,'--kind',kind,'--width',str(width),'--seed',str(seed),*opts],stdout=out,stderr=subprocess.STDOUT)
 print(task,kind,seed,p.returncode,flush=True)
 if p.returncode: raise RuntimeError(job)
if __name__=='__main__':
 task=sys.argv[1]
 widths=[('exchange',48),('independent',48),('gru',44),('transformer',48)] if task=='language' else [('exchange',32),('independent',32),('gru',28),('transformer',32)]
 jobs=[(task,kind,width,seed) for seed in range(3) for kind,width in widths]
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(run,jobs))
