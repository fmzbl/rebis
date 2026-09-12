import concurrent.futures, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(job):
 kind,width,seed=job
 with (ROOT/'results'/f'log_{kind}_{seed}.txt').open('w') as out:
  p=subprocess.run([sys.executable,str(ROOT/'src/train.py'),'--kind',kind,'--width',str(width),'--seed',str(seed),'--steps','1200'],stdout=out,stderr=subprocess.STDOUT)
 print(kind,seed,p.returncode,flush=True)
 if p.returncode: raise RuntimeError((kind,seed))
if __name__=='__main__':
 jobs=[(kind,width,seed) for seed in range(3) for kind,width in [('ridge',48),('ridge_window',48),('delta',48),('gru',44),('transformer',52)]]
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(run,jobs))
