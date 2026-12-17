"""Recompute the published comparisons. Python 3.10+, no network or accelerators."""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_files():
    for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ', 1)
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name)


def rows(name):
    with (DATA / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def index(records, *keys):
    result = {}
    for row in records:
        key = tuple(row[k] for k in keys)
        require(key not in result, f'duplicate {key}')
        result[key] = row
    return result


def task_metrics(group):
    off, on = 'v2_off', 'v2_on'
    lost = sum(x[off] == '1' and x[on] == '0' for x in group)
    gained = sum(x[off] == '0' and x[on] == '1' for x in group)
    flips = lost + gained
    # Continuity-corrected McNemar, as in the recorded evaluation.
    p = math.erfc(max(0, abs(lost - gained) - 1) / math.sqrt(2 * flips)) if flips else 1.0
    times = [median(float(x['seconds_' + arm]) for x in group) for arm in (off, on)]
    return dict(n=len(group), lost=lost, gained=gained, p=p, seconds=times,
                speedup=times[0] / times[1])


def benchmarks():
    items = rows('paired_tasks')
    index(items, 'dataset', 'id_sha256')
    summary = index(rows('quality_9'), 'dataset', 'run')
    outcomes = {}
    for name in ('GSM8K', 'HumanEval', 'MATH-500'):
        group = [x for x in items if x['dataset'] == name]
        stats = task_metrics(group)
        scores = []
        for col, run in [('v1_on', 'v1_spec7_greedy'), ('v2_off', 'v2_baseline_greedy'),
                         ('v2_on', 'v2_spec7_greedy')]:
            record = summary[name, run]
            correct = sum(int(x[col]) for x in group)
            require(len(group) == int(record['n']) and correct == int(record['correct']), name)
            scores.append(correct)
        outcomes[name] = dict(stats, correct=scores)
    v1 = summary['GSM8K', 'v1_spec7_greedy']
    traces = rows('v1_gsm8k')
    index(traces, 'index')
    repeated = hashlib.sha256(b'!' * 1024).hexdigest()
    empty = hashlib.sha256(b'').hexdigest()
    require(len(traces) == int(v1['n']) and all(x['reasoning'] == repeated and
            x['answer'] == empty for x in traces), 'repetition evidence')
    return outcomes, float(v1['accepted_tokens']) / float(v1['draft_tokens'])


def check_fork(fork, last):
    off, on = fork['off'], fork['on']
    require(off['choice'] != on['choice'], 'identical choices at fork')
    for arm in (off, on):
        require(len(arm['top5']) == 5 and str(arm['choice']) in arm['top5'], 'candidate mismatch')
    scores = sorted(off['top5'].values(), reverse=True)
    require(math.isclose(scores[0] - scores[1], float(last['baseline_margin'])), 'margin mismatch')
    overlap = len(off['top5'].keys() & on['top5'].keys())
    require(overlap == int(last['intersection_count']), 'overlap mismatch')
    return overlap == 5


def check_prefix(seq, group):
    # Include the first differing choice: its conditioning prefix is still shared.
    div = int(seq['first_divergence'])
    exact = seq['exact_match'] == 'True'
    require((div == -1) if exact else (div >= 0), 'bad fork index')
    a, b = int(seq['length_baseline']), int(seq['length_spec'])
    require(a == b if exact else div < min(a, b), 'length mismatch')
    require(len(group) == (a if exact else div + 1), 'unshared context')
    for i, row in enumerate(group):
        require(int(row['position']) == i and int(row['first_divergence']) == int(i == div),
                'misaligned prefix')


def token_diagnostics():
    seqs = index(rows('tokens_30'), 'id')
    identity = index(rows('v2_identity'), 'id')
    forks = index(json.loads((DATA / 'forks.json').read_text()), 'id')
    obs = rows('v2_top5')
    groups = defaultdict(list)
    for row in obs:
        groups[row['id'],].append(row)
    require(seqs.keys() == identity.keys() == groups.keys(), 'unpaired prompt')
    require(forks.keys() == {k for k, s in seqs.items() if s['exact_match'] == 'False'}, 'fork coverage')
    same_set = capped = 0
    for key, seq in seqs.items():
        ids = identity[key]
        require(ids['input_off'] == ids['input_on'] and ids['payload_off'] == ids['payload_on'], key)
        require((ids['output_off'] == ids['output_on']) == (key not in forks), key)
        check_prefix(seq, groups[key])
        if key in forks:
            require(forks[key]['position'] == int(seq['first_divergence']), key)
            same_set += check_fork(forks[key], groups[key][-1])
        elif seq['finish_baseline'] == seq['finish_spec'] == 'length':
            capped += 1
    repeats = rows('repeats')
    index(repeats, 'v2_arm', 'id')
    for row in repeats:
        arm = {'base': 'off', 'spec7': 'on'}[row['v2_arm']]
        require(row['repeat_sha256'] == row['primary_sha256'] ==
                identity[row['id'],]['output_' + arm], 'repeat mismatch')
    margins = [median(float(x['baseline_margin']) for x in obs if x['first_divergence'] == flag)
               for flag in ('1', '0')]
    return dict(pairs=len(seqs), exact=len(seqs)-len(forks), capped=capped, forks=len(forks),
                identical_sets_at_fork=same_set, positions=len(obs), repeats=len(repeats),
                overlap=sum(int(x['intersection_count']) for x in obs)/(5*len(obs)),
                median_margin_fork_match=margins)


def throughput():
    perf = index(rows('performance_48'), 'gamma', 'concurrency', 'mode')
    changes = {}
    for g in ('1', '3', '5', '7'):
        for c in ('1', '4', '8', '16'):
            a, b = [float(perf[g, c, v]['output_tok_s']) for v in ('v1', 'v2')]
            changes[f'{g}/{c}'] = 100 * (b/a - 1)
    return changes


def report():
    check_files()
    tasks, acceptance = benchmarks()
    return dict(tasks=tasks, v1_gsm8k_acceptance=acceptance, tokens=token_diagnostics(),
                v2_vs_v1_throughput_pct=throughput())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='output unrounded metrics')
    parser.add_argument('--fork', metavar='ID', help='show candidate IDs and logprobs at a first fork')
    args = parser.parse_args()
    result = report()
    if args.fork:
        sample = index(json.loads((DATA / 'forks.json').read_text()), 'id').get((args.fork,))
        if not sample:
            parser.error('no recorded fork for this ID; see data/forks.json')
        print(json.dumps(sample, indent=2))
    elif args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"V1 GSM8K draft acceptance: {result['v1_gsm8k_acceptance']:.2%}")
        print('Correct [V1 on, V2 off, V2 on] | V2 off/on E2E ratio | lost / gained | p')
        for name, s in result['tasks'].items():
            print(f"{name}: {s['correct']} of {s['n']} | {s['speedup']:.2f}x | "
                  f"{s['lost']} / {s['gained']} | {s['p']:.3f}")
        t = result['tokens']
        print(f"V2 exact: {t['exact']}/{t['pairs']} ({t['capped']} capped); "
              f"same top-5 at fork: {t['identical_sets_at_fork']}/{t['forks']}; "
              f"mean overlap: {t['overlap']:.2%}")
        v = result['v2_vs_v1_throughput_pct'].values()
        print(f'V2 vs V1 eager: {sum(x < 0 for x in v)}/{len(v)} lower; range {min(v):+.1f}% to {max(v):+.1f}%')
