"""Reconcile recorded extension experiments, without executing any entry bytes."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
import subprocess
import sys

from check import decode, need

RESULTS = Path('results')
TARGETS = ('log1pmx', 'expm1mx')
KEYS = set(product(TARGETS, ('sampled','tight'), ('fast','off')))


def lines(file):
    return (RESULTS / (file+'.txt')).read_text().splitlines()


def compare_oracles(name):
    rows = lines(name)
    expected = (RESULTS/'oracles.sha256').read_text().splitlines()
    need(len(expected)==2 and all(rows.count(s)==1 for s in expected), name+' oracle identity')
    for target in TARGETS:
        need(f'work/{target}.oracle: OK' in rows, name+' digest')
        version = '2.4.2 160' if name == 'mpfr-legacy' else '4.2.1 192'
        for i in range(4):
            need(rows.count(f'MPFR {version} bits {target} [{i<<21},{(i+1)<<21}) resolved')==1,
                 name+' missing or duplicate MPFR range')


def linux():
    rows = lines('linux-arm64')
    entries = set()
    for target, style, mode in KEYS:
        sub = 'proofs/tight' if style == 'tight' else 'proofs'
        body = Path(sub, f'{target}-{mode}.bin').read_bytes()
        digest = sha256(body).hexdigest()
        flags = decode(body, target)[1]
        key = f'{target}-listing-{style}-{mode}'
        entries.add(f'PASS {key} {len(body)} {digest} mask {flags} matched 8388608')
    actual = [r for r in rows if ' matched ' in r]
    need(len(actual)==8 and entries == set(actual), 'Linux entry results')
    refused = {f'{name}-{cc}-{cpu}-{mode}' for name, cc in product(TARGETS, ('clang','g++'))
               for cpu in (['apple-m1','generic'] if cc=='clang' else ['generic'])
               for mode in (['fast','on','off'] if cc=='clang' else ['fast','off'])}
    logs = [r.split()[1] for r in rows if r.startswith('REJECT ')]
    need(len(logs)==16 and set(logs)==refused, 'Linux compiler coverage')
    need('PASS archived 67108864 native returns, fresh builds 16 accepted 0 rejected 16 additional native returns 0' in rows)


def explorer():
    rows = lines('explorer-full')
    checked = []
    for r in rows:
        m = re.fullmatch(r'PASS complete (\S+) 8388608 MPFR returns and all 32 block records in \d+ ms',r)
        if m:
            checked.append(tuple(m[1].split('/')))
    need(len(checked)==8 and set(checked)==KEYS, 'incomplete browser return check')
    need(rows.count('PASS complete 33554432 returns checked')==2)
    for key in KEYS:
        tag = '/'.join(key)
        need(f'PASS {tag} 8626 inputs' in lines('explorer-check'))
        size = 140 if key[-1]=='fast' else 156
        need(f'PASS  {tag} {size} reassembled entry bytes' in lines('listings'))


def gappa():
    rows = lines('gappa')
    witness = subprocess.check_output([sys.executable,'lemmas/midpoint.py'], text=True)
    need(all(line in rows for line in witness.splitlines()), 'uniform bound example')
    generated = subprocess.check_output([sys.executable,'lemmas/gappa.py','--show'], text=True)
    goals = re.findall(r'^# (\w+)$', generated, re.M)
    need(len(set(goals))==len(goals)==20 and sum(g.startswith('point_') for g in goals)==4)
    need(generated.count('path - poly in [-1b-78,1b-78]')==16)
    results = [r.split() for r in rows if re.fullmatch(r'PASS \w+ Gappa [0-9.]+ coqc [0-9.]+ seconds',r)]
    need(sorted(r[1] for r in results)==sorted(goals), 'proof goal set')
    total, = [r.split() for r in rows if r.startswith('PASS 16 path bounds and 4 narrowings ')]
    time = {field:float(total[total.index(field)+1]) for field in ('Gappa','coqc','coqchk')}
    for field in ('Gappa','coqc'):
        need(abs(time[field]-sum(float(row[row.index(field)+1]) for row in results))<0.000011)
    need('PASS refused false positive error interval [1,2]' in rows)
    paper = Path('paper/main.tex').read_text()
    need(all(f'{seconds:.3f}' in paper for seconds in time.values()), 'paper Coq timings')
    need('0.9067' in paper and '0.9068' in paper and 'b097560b' in paper and 'b097560c' in paper)


def upstream():
    rows = lines('upstream-checkout')
    need(rows[1]=='e0a3599597503f2af90311c82e2ca92dc06c789a' and int(rows[2])==694)
    need(rows[3].split()[0] == sha256(Path('core-math-roundproof.patch').read_bytes()).hexdigest())
    need('PASS forward application' in rows and 'PASS reverse applicability' in rows
         and 'PASS existing tracked files unchanged' in rows)
    for target, style, mode in KEYS:
        name = ('tight-' if style == 'tight' else 'RP-')+mode
        entry, = [line for line in rows if line.startswith(f'{target},{name},')]
        need(entry.split(',')[2]=='0')


if __name__=='__main__':
    for name in ('mpfr-legacy','linux-arm64','explorer-full'):
        compare_oracles(name)
    linux()
    explorer()
    gappa()
    upstream()
    print('PASS  native Linux, explorer, Coq claims, midpoint witness and full checkout logs')
