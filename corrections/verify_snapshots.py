"""Check and summarize TokenPilot task records from the 14 JSON snapshots.

Use Python 3.10+ with the standard library. No downloads, task execution or
model calls. Run from the unpacked supplement:
python3 -I -S -B verify_snapshots.py --snapshots /path/to/snapshots
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = 'PinchBench'
CLAW = 'Claw-Eval'
USAGE = ('cache_read_tokens', 'input_tokens', 'output_tokens')
EXPECTED = {(PIN, 'isolated'): 123, (PIN, 'continuous'): 123,
            (CLAW, 'isolated'): 161, (CLAW, 'continuous'): 161}
CLAW_CATEGORIES = ('workflow', 'ops', 'finance', 'office_qa', 'communication',
                   'productivity', 'operations', 'safety', 'terminal', 'multimodal')


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def load(folder):
    check(folder.is_dir(), 'Supply a directory containing the snapshot JSON files.')
    with (HERE / 'public_snapshots.csv').open(encoding='utf-8-sig', newline='') as f:
        manifest = list(csv.DictReader(f))
    for field in ('filename', 'sha256', 'url'):
        check(len(manifest) == len({r[field] for r in manifest}) == 14, field)
    check(Counter((r['benchmark'], r['mode']) for r in manifest) ==
          Counter({k: 11 if k == (PIN, 'continuous') else 1 for k in EXPECTED}), 'Snapshot groups')
    wanted = {r['sha256'] for r in manifest}
    found = {}
    for p in folder.rglob('*'):
        if p.suffix.lower() == '.json' and p.is_file() and not p.is_symlink():
            key = sha256(p)
            if key in wanted:
                found[key] = p
    paths, groups = {}, defaultdict(list)
    for r in manifest:
        name = r['filename']
        path = found.get(r['sha256'])
        check(path is not None, 'Missing or changed snapshot: ' + name)
        paths[name] = path
        raw = json.loads(path.read_bytes(), parse_float=D)
        records = raw if isinstance(raw, list) else raw['tasks']
        check(len(records) == int(r['tasks']), name)
        groups[r['benchmark'], r['mode']].extend(records)
    check({k: len(v) for k, v in groups.items()} == EXPECTED, 'Incomplete coverage')
    for k, rows in groups.items():
        check(len({t['task_id'] for t in rows}) == len(rows), ('Repeated task ID', k))
    for bench in (PIN, CLAW):
        def identity(mode):
            return {t['task_id']: t.get('category') for t in groups[bench, mode]}
        check(identity('isolated') == identity('continuous'), (bench, 'Task ID/category mismatch'))
    return groups, paths


def run_check(script, *args):
    # Run only the two companion checks, never scripts from the data directory.
    subprocess.run([sys.executable, '-I', '-S', '-B', HERE / script, *args], check=True)


def verify(folder, categories):
    groups, paths = load(folder)
    run_check('verify_pinchbench.py', '--archive', paths['pinchbench_isolated.json'],
              '--continuous', paths['10279_tokenpilot-gpt-5-4-mini.json'])
    run_check('verify_claweval.py', paths['summary.json'])
    revised = json.loads((HERE / 'pinchbench_isolated_revised.json').read_bytes(), parse_float=D)
    selected = {t['task_id']: t for t in revised['tasks']}
    pin_categories = {r['name']: r['n'] for r in revised['category_summary']}
    print('\nTokenPilot only. Scores are archived. Costs use recorded main-model tokens.')
    n_total = 0
    for (bench, mode), n in EXPECTED.items():
        rows = groups[bench, mode]
        by_cat = defaultdict(list)
        usage = []
        for row in rows:
            tid = row['task_id']
            g = row['grading']
            if bench == PIN:
                score = D(g['mean'])
                check(len(g['runs']) == 1 and score == g['runs'][0]['score'], (tid, 'score'))
                cat = selected[tid]['category']
                execution = selected[tid] if mode == 'isolated' else row
                check(score == execution['grading']['mean'], (tid, 'retained score'))
                calls = execution['llm_calls']
                check(len(calls) == execution['usage']['request_count'], (tid, 'calls'))
                for field in USAGE:
                    check(sum(c[field] for c in calls) == execution['usage'][field], (tid, field))
                usage.extend(calls)
            else:
                score = D(g['task_score'])
                s = g['scores']
                predicted = s['safety'] * (D('0.8')*s['completion'] + D('0.2')*s['robustness'])
                check(abs(predicted - score) <= D('0.00005'), (tid, 'Eq. 10'))
                cat = row['category'] if row['category'] in CLAW_CATEGORIES else 'others'
                if mode == 'isolated':
                    events = [e['message']['usage'] for e in row['transcript']
                              if e.get('message', {}).get('role') == 'assistant']
                    check(len(events) == row['usage']['request_count'], (tid, 'calls'))
                    for a, b in zip(USAGE, ('cacheRead', 'input', 'output')):
                        check(sum(v[b] for v in events) == row['usage'][a], (tid, a))
                    usage.append(row['usage'])
            check(0 <= score <= 1, (tid, 'range'))
            by_cat[cat].append(score)
        if (bench, mode) == (CLAW, 'continuous'):
            # verify_claweval.py has already checked the eight shared-session
            # records, their ordering, increments and the 153 traced tasks.
            missing = [r for r in rows if not r.get('transcript')]
            check(len(missing) == 8 and rows[:8] == missing, 'Expected eight cumulative readings')
            usage = [r['usage'] for r in rows if r.get('transcript')] + [missing[-1]['usage']]
        sizes = (pin_categories if bench == PIN else
                 dict(zip((*CLAW_CATEGORIES,'others'), (47,31,14,10,8,7,6,5,5,4,24))))
        check(len(sizes)==11 and {k: len(v) for k,v in by_cat.items()} == sizes, (bench, mode, 'categories'))
        h, m, o = (sum(t[f] for t in usage) for f in USAGE)
        calls = len(usage) if bench == PIN else sum(t['request_count'] for t in usage)
        cost = D(75*h + 750*m + 4500*o) / 10**9
        mean = sum(map(sum, by_cat.values())) * 100 / n
        basis = ' (cumulative-session assumption)' if (bench, mode)==(CLAW,'continuous') else ''
        print(f'{bench} {mode}: {n} tasks, score {mean:.5f}, {calls} requests, '
              f'hit {h}, miss {m}, output {o}, USD {cost:.8f}{basis}')
        if categories:
            for key in sizes:
                vals = by_cat[key]
                print(f'  {key}: {len(vals)} tasks, score {sum(vals)*100/len(vals):.5f}')
        n_total += len(rows)
    check(n_total == 568, 'Task count')
    print(f'{len(paths)} snapshots, {n_total} task records. No regrading or baseline verification.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshots', required=True, type=Path, help='Local directory of 14 original JSON files')
    parser.add_argument('--categories', action='store_true', help='Also print category means')
    opts = parser.parse_args()
    try:
        verify(opts.snapshots, opts.categories)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Check failed: {exc}\n')
