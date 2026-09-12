"""Declared second operator, identical budgets, all seeds retained."""
import concurrent.futures
from suite import run
if __name__=='__main__':
 jobs=[(task,'reflection',48 if task=='language' else 32,seed) for seed in range(3) for task in ['care','language']]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: list(pool.map(run,jobs))
