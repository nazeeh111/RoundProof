"""Reconcile raw trials, machine entries, proof summaries, and paper tables."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from check import decode, need
from capture import inputs, digest

TARGETS = ('log1pmx', 'expm1mx')
RESULTS = Path('results')
PAPER = Path('paper')
N = 1 << 23


def table(file):
    with (RESULTS / file).open(newline='') as f:
        return list(csv.DictReader(f))


def include(name, lines):
    path = PAPER / (name + '.tex')
    content = '\n'.join(lines) + '\n'
    if sys.argv[1:] == ['--write']:
        path.write_text(content)
    need(path.read_text() == content, 'stale paper include ' + str(path))


def proof(base, name):
    raw = base.with_suffix('.bin').read_bytes()
    record = json.loads(base.with_suffix('.json').read_bytes())
    need(record['sha256'] == hashlib.sha256(raw).hexdigest(), str(base))
    need(record['graph'] == decode(raw, name), str(base))
    return record


def coverage():
    rows = table('mixed.csv')
    need(len(rows) == 32, 'mixed mask count')
    for name in TARGETS:
        for root in (Path('proofs'), Path('proofs/tight')):
            fast = proof(root / (name + '-fast'), name)
            off = proof(root / (name + '-off'), name)
            need(fast['graph'][1] == 15 and off['graph'][1] == 0)
            need(fast['blocks'] == off['blocks'] and len(fast['blocks']) == 32)
            slow, wrong, risks, error, clearance = zip(*fast['blocks'])
            print(root, name, 'fallback, wrong, risks, error, clearance',
                  sum(slow), sum(wrong), sum(risks), max(error), min(clearance))
        explicit = proof(Path('fixtures') / (name + '-explicit'), name)
        need(explicit['sha256'] != fast['sha256'] and explicit['graph'] == fast['graph'])
        need(explicit['blocks'] == fast['blocks'])
        for mask in range(16):
            row, = [r for r in rows if r['target'] == name and int(r['flags']) == mask]
            need(int(row['matched']) == N and int(row['fallbacks']) == sum(slow))
            need(int(row['bytes']) == 4 * (39 - mask.bit_count()))
            need(row['reuse'] == ('enclosures' if mask else 'none'))
            if mask in (0, 15):
                need(row['sha256'] == (explicit if mask else off)['sha256'])


def oracle_hashes(lines):
    hashes = {}
    for line in lines:
        value, path = line.split()
        need(path not in hashes, 'duplicate oracle')
        need(len(value) == 64 and all(c in '0123456789abcdef' for c in value), 'digest')
        hashes[path] = value
    need(set(hashes) == {f'work/{name}.oracle' for name in TARGETS}, 'missing or extra oracle')
    for name in TARGETS:
        path = f'work/{name}.oracle'
        value = hashes[path]
        for log in ('mpfr.txt', 'mpfr-repeat.txt', 'mpfr-modern.txt'):
            rows = (RESULTS / log).read_text().splitlines()
            need(rows.count(f'{value}  {path}') == 1, 'oracle disagreement in ' + log)
            for i in range(0, N, N//4):
                suffix = f'{name} [{i},{i+N//4}) resolved'
                need(sum(r.endswith(suffix) for r in rows) == 1, 'MPFR coverage ' + name)
        line, = [row for row in (RESULTS / 'rational.txt').read_text().splitlines()
                 if row.startswith(f'{name} resolved {N} ')]
        need(line.split()[-1] == value, 'rational hash ' + name)
    return hashes


def run_manifest():
    lines = (RESULTS / 'oracles.sha256').read_text().splitlines()
    hashes = oracle_hashes(lines)
    for malformed in ([], lines[:1], [lines[0]]*2,
                      [f'{lines[i].split()[0]}  {lines[1-i].split()[1]}' for i in (0, 1)]):
        try:
            oracle_hashes(malformed)
        except ValueError:
            continue
        raise AssertionError('accepted a malformed oracle manifest')
    run = json.loads((RESULTS / 'run.json').read_text())
    need(run['trials'] == 7 and run['calls_per_trial'] == 2097152)
    need(run['outputs'] == {f: digest(RESULTS / f) for f in ('bench-bound.csv', 'trials-bound.csv')},
         'recorded CSV drift')
    recorded = run['pre_post_sha256']
    need(set(recorded) == {str(p) for p in inputs()}, 'recorded inputs')
    for p in inputs():
        value = recorded[str(p)]
        need(len(value) == 64 and all(c in '0123456789abcdef' for c in value))
        if p.parts[0] != 'work':
            need(value == digest(p), 'benchmark artifact drift: ' + str(p))
        elif p.suffix == '.oracle':
            need(value == hashes[str(p)], 'recorded reference')


def cross():
    rows = (RESULTS / 'cross.txt').read_text().splitlines()[1:]
    need(len(rows) == 24)
    seen = set()
    for row in rows:
        name, tag, mode, cpu, length, value, verdict, *fields = row.split()
        need(name in TARGETS and tag in ('sampled', 'tight') and mode in ('fast', 'on', 'off'))
        need(cpu in ('generic', 'apple-m1'))
        seen.add((name, tag, mode, cpu))
        need(int(length) == (156 if mode == 'off' else 140))
        if cpu == 'generic':
            need(verdict == 'REJECT' and fields == ['unsupported', 'instruction', 'graph'])
            if tag == 'sampled' and mode == 'fast':
                need(value == digest(Path('fixtures', name + '-armv8.bin')))
        else:
            need(verdict == 'PASS' and fields[0] == ('0' if mode == 'off' else '15'))
            if mode == 'on':
                need(fields[1:] == ['graph', 'new'])
                if tag == 'tight':
                    need(value == digest(Path('fixtures', name + '-explicit.bin')))
            else:
                root = Path('proofs') if tag == 'sampled' else Path('proofs/tight')
                need(value == digest(root / (name + '-' + mode + '.bin')))
    need(len(seen) == 24, 'duplicate cross target')


def profile():
    blocks = proof(Path('proofs/tight/log1pmx-fast'), 'log1pmx')['blocks']
    lines = [r'\setlength{\unitlength}{1pt}', r'\begin{picture}(427,142)',
             r'\put(31,132){\small Maximum error in guard bins}']
    for tick in range(0, 401, 100):
        y = 22 + tick / 4
        lines.append(rf'\put(0,{y:g}){{\makebox(26,0)[r]{{\small {tick}}}}}')
        lines.append(rf'\put(31,{y:g}){{\color[gray]{{0.82}}\rule{{352pt}}{{0.35pt}}}}')
    for i, block in enumerate(blocks):
        x = 32 + 11*i
        height = block[3] / 8192 / 4
        lines.append(rf'\put({x},22){{\color[gray]{{0.34}}\rule{{9pt}}{{{height:.3f}pt}}}}')
        if i in (0, 7, 15, 23, 31):
            lines.append(rf'\put({x+4},12){{\makebox(0,0){{\small {i+1}}}}}')
    lines += [r'\put(31,87){\color[rgb]{0.65,0.14,0.03}\rule{352pt}{1.2pt}}',
              r'\put(387,87){\makebox(0,0)[l]{\small \(r=260\)}}',
              r'\put(203,1){\makebox(0,0){\small Input block}}', r'\end{picture}']
    include('profile', lines)


def costs():
    data = table('cost.csv')
    need(len(data) == 50)
    stages = [('cold-fast', 'Cold fused', 'none'), ('cold-off', 'Cold split', 'none'),
              ('changed-off', 'Split after fused', 'enclosures'),
              ('same-off', 'Identical split again', 'graph'),
              ('full-off', 'Full split regeneration', 'none')]
    lines = [r'\begin{table}[h]\centering\small',
             r'\caption{Replay of the minimum-radius bodies. Times in wall seconds.}',
             r'\begin{tabular}{@{}lrrr@{}}\toprule',
             r'Stage & \(\logr\) & \(\expr\) & Reused execution blocks\\\midrule']
    for stage, label, reuse in stages:
        times = []
        for name in TARGETS:
            records = [row for row in data if row['target'] == name and row['stage'] == stage]
            need(sorted(int(r['trial']) for r in records) == list(range(5)))
            for r in records:
                need(r['reuse'] == reuse and float(r['wall_seconds']) > 0)
                need(int(r['centers_reused']) == (0 if reuse == 'none' else N))
                need(int(r['blocks_reused']) == (32 if reuse == 'graph' else 0))
            t = median(float(r['wall_seconds']) for r in records)
            times.append(f'{t:.6f}' if t < 1 else f'{t:.3f}')
        lines.append(' & '.join([label, *times, '32' if reuse == 'graph' else '0']) + r'\\')
    lines.append(r'\bottomrule\end{tabular}\end{table}')
    include('timing', lines)


def benchmarks():
    methods = [('control', 'Identity'), ('RP-fast', 'Sampled, fused'),
               ('RP-off', 'Sampled, split'), ('tight-fast', 'Minimum, fused'),
               ('tight-off', 'Minimum, split'), ('always-quintic', 'Always quintic'),
               ('Apple-f32', 'Apple binary32'), ('Apple-f64', 'Apple binary64'),
               ('CORE-f32', 'CORE binary32'), ('atanh-series', 'Atanh series')]
    tables = []
    for tag in ('tight', 'tight-repeat', 'bound'):
        data = table('bench-' + tag + '.csv')
        trials = table('trials-' + tag + '.csv')
        need(len(data) == 19 and len(trials) == 133)
        summary = {}
        for row in data:
            key = (row['target'], row['method'])
            need(key not in summary)
            summary[key] = row
            subset = [t for t in trials if (t['target'], t['method']) == key]
            need(sorted(int(t['trial']) for t in subset) == list(range(7)))
            for clock in ('wall', 'cpu'):
                for kind in ('independent', 'chain'):
                    column = clock + '_' + kind + '_ns'
                    estimate = median(float(t[column]) for t in subset) / 2097152
                    published = float(row[('ns_' if clock == 'wall' else 'cpu_') + kind])
                    need(estimate > 0 and abs(estimate - published) < 0.000501, str(key))
            if row['method'].startswith(('RP-', 'tight-')):
                need(int(row['errors']) == 0)
                need(int(row['certified_bytes']) == (140 if key[1].endswith('fast') else 156))
        tables.append(summary)
    lines = [r'\begin{tabular}{@{}lrrrrrr@{}}\toprule',
             r' & \multicolumn{3}{c}{Logarithmic residual} & \multicolumn{3}{c}{Exponential residual}\\',
             r'\cmidrule(lr){2-4}\cmidrule(l){5-7}',
             r'Method & Indep. & Chain & Errors & Indep. & Chain & Errors\\\midrule']
    for method, label in methods:
        entries = [label]
        for target in TARGETS:
            if method == 'atanh-series' and target == TARGETS[1]:
                entries.extend(['---'] * 3)
                continue
            a, b, c = (dataset[target, method] for dataset in tables)
            for k in ('errors', 'first_bad_bits', 'certified_bytes'):
                need(a[k] == b[k] == c[k], f'{method} {target} {k}')
            errors = '---' if method == 'control' else format(int(a['errors']), ',')
            entries.extend([a['cpu_independent'], a['cpu_chain'], errors])
        lines.append(' & '.join(entries) + r'\\')
    lines.append(r'\bottomrule\end{tabular}')
    include('throughput', lines)


if __name__ == '__main__':
    need(sys.argv[1:] in ([], ['--write']), 'usage: python3 evidence.py [--write]')
    coverage()
    run_manifest()
    cross()
    profile()
    costs()
    benchmarks()
    print('PASS  archived evidence and paper includes')
