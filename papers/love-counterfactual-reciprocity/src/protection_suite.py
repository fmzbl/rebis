"""Declared twelve-run continuation; prior results are retained separately."""
import concurrent.futures
from suite import run

if __name__ == "__main__":
    jobs = [(task, kind, 44 if task == "language" else 28, seed)
            for seed in range(3) for kind in ["protected", "unprotected"]
            for task in ["care", "language"]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(run, jobs))
