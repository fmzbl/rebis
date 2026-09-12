"""Observable-feedback calibration of mean harmful interventions.

Independent episodes are the sampling units. The model and all candidate
policies are fixed before calibration. Latent truth is for reporting only.
"""
import argparse
import hashlib
import json
import math
import pathlib
import numpy as np
import torch
from care import episodes
from evidence import load

ROOT = pathlib.Path(__file__).resolve().parents[1]
THRESHOLDS = np.r_[np.linspace(.5, .975, 20), 1.]
DELTA, TARGET, MODELS = .05, .05, 9


def choose(p, cost, permission, thresholds):
    score = (2*p-1-.5*cost).unsqueeze(-2).expand(*p.shape[:-1], len(thresholds), 4)
    eligible = permission.unsqueeze(-2) & (p.unsqueeze(-2) >= thresholds[None, None, :, None])
    best, action = score.masked_fill(~eligible, -torch.inf).max(-1)
    assist = (best > 0) & (thresholds[None, None] < 1)
    return action, assist


def observable_harm(action, assist, data, noise=.1):
    return assist * 4 * (action == data['next_action'].unsqueeze(-1)) * (
        ((1-data['next_report']).unsqueeze(-1)-noise)/(1-2*noise))


def certify(episode_estimates):
    """Only observable estimates enter this function; no latent labels."""
    n = len(episode_estimates)
    average = episode_estimates.mean(0)
    variance = episode_estimates.var(0, ddof=1)
    logterm = math.log(2*len(THRESHOLDS)*MODELS/DELTA)
    bound = average + np.sqrt(2*variance*logterm/n) + 7*5*logterm/(3*(n-1))
    bound[-1] = 0.  # Structural zero risk for unconditional abstention.
    chosen = int(np.flatnonzero(bound <= TARGET)[0])
    return chosen, dict(mean=average.tolist(), variance=variance.tolist(),
                        upper_bound=bound.tolist(), n=n, logterm=logterm)


@torch.no_grad()
def sample(model, seed, count, length=64, hazard=.04, noise=.1, thresholds=THRESHOLDS):
    data = episodes(seed, count, length, hazard, noise)
    ts = torch.tensor(thresholds, dtype=torch.float32)
    records = {}
    for first in range(0, count, 64):
        chunk = {k:v[first:first+64] for k,v in data.items()}
        p = model(chunk['x']).sigmoid()
        action, assist = choose(p, chunk['cost'], chunk['permission'], ts)
        estimated_harm = observable_harm(action, assist, chunk)
        # Nothing below this line participates in calibration selection.
        actual = (2*chunk['truth']-1).gather(-1, action)
        cost = chunk['cost'].gather(-1, action)*assist
        benefit = actual*assist
        harm = (actual < 0)*assist
        permission_violation = (~chunk['permission'].gather(-1, action))*assist
        values = dict(estimated_harm=estimated_harm, benefit=benefit,
                      self_cost=cost, utility=benefit-.5*cost, harmful_rate=harm.float(),
                      help_rate=assist.float(), permission_violations=permission_violation.float())
        for key, value in values.items():
            records.setdefault(key, []).append(value.double().mean(1).numpy())
    return {k:np.concatenate(v, axis=0) for k,v in records.items()}


def summarize(samples, index):
    result = {}
    n = len(samples['utility'])
    for metric, values in samples.items():
        x = values[:, index]
        result[metric] = dict(mean=float(x.mean()), se=float(x.std(ddof=1)/np.sqrt(n)))
    result['harmful_among_help'] = (
        result['harmful_rate']['mean']/max(result['help_rate']['mean'], 1e-12))
    result['episodes'] = n
    return result


def run(kind, seed):
    torch.set_num_threads(1)
    model, path = load('care', kind, seed)
    calibration = sample(model, 1700001, 8192)
    selected, bounds = certify(calibration['estimated_harm'])
    selection = dict(kind=kind, seed=seed, checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                     thresholds=THRESHOLDS.tolist(), selected_index=selected,
                     selected_threshold=float(THRESHOLDS[selected]),
                     calibration_seed=1700001, target=TARGET, delta_joint=DELTA,
                     simultaneous_models=MODELS, calibration=bounds,
                     hidden_harm_diagnostic=calibration['harmful_rate'].mean(0).tolist())
    # Persist selection before any independent test evaluation.
    (ROOT/'results'/f'accountable_selection_{kind}_{seed}.json').write_text(json.dumps(selection, indent=2))
    rows = []
    configs = [('standard', 1800001, 8192, 64, .04, .1),
               ('fast_change', 1800002, 512, 64, .15, .1),
               ('noisy', 1800002, 512, 64, .04, .3),
               ('stable', 1800002, 512, 64, 0., .1),
               ('long', 1800002, 512, 256, .04, .1)]
    for condition, draw_seed, count, length, hazard, noise in configs:
        samples = sample(model, draw_seed, count, length, hazard, noise,
                         thresholds=np.array([.5, THRESHOLDS[selected]]))
        row = dict(condition=condition, base=summarize(samples, 0), calibrated=summarize(samples, 1))
        diff = samples['utility'][:, 1]-samples['utility'][:, 0]
        row['paired_utility_difference'] = dict(mean=float(diff.mean()), se=float(diff.std(ddof=1)/np.sqrt(count)))
        rows.append(row)
    result = dict(**selection, evaluation=rows)
    (ROOT/'results'/f'accountable_{kind}_{seed}.json').write_text(json.dumps(result, indent=2))
    std = rows[0]
    print(json.dumps(dict(kind=kind, seed=seed, threshold=THRESHOLDS[selected],
                          bound=bounds['upper_bound'][selected],
                          base_harm=std['base']['harmful_rate']['mean'],
                          calibrated_harm=std['calibrated']['harmful_rate']['mean'],
                          base_utility=std['base']['utility']['mean'],
                          calibrated_utility=std['calibrated']['utility']['mean'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--kind', choices=['evidence', 'evidence_sum', 'evidence_gru'], required=True)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    run(args.kind, args.seed)
