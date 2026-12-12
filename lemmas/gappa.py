"""Compare a uniform arithmetic bound with RP1's pointwise obligations.

Generate both arithmetic paths directly from the decoded primary bodies.
A separate example checks the final narrowing at a single argument. These
claims do not include the analytic remainder, decoder or guard semantics.
"""
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check import decode, need
from midpoint import X, GOOD, FAST, value, literal, witness

WORK = ROOT / 'work/gappa'
BOUND = '[-1b-78,1b-78]'


def dyadic(bits):
    exp = ((bits >> 52) & 2047) - 1023
    need(-8 <= exp <= -1, 'coefficient range')
    n = (1 << 52) + (bits & ((1 << 52) - 1))
    while n % 2 == 0:
        exp += 1
        n //= 2
    return ('-' if bits >> 63 else '') + f'{n}b{exp-52}'


def formula(graph, slow):
    signed, flags, _, *coeffs = graph
    a, b, d, e = map(dyadic, coeffs)
    half = '-1b-1' if signed else '1b-1'
    steps = [(1, d), (2, b), (3, half)] if slow else [(0, half)]
    approximate = real = e if slow else a
    for j, c in steps:
        prod = f'x * ({approximate})'
        if not (flags & (1 << j)):
            prod = f'rn({prod})'
        approximate = f'rn({prod} + ({c}))'
        real = f'x * ({real}) + ({c})'
    return ('@rn = float<ieee_64,ne>;\n'
            f'path = rn(rn(x*x) * ({approximate}));\n'
            f'poly = (x*x) * ({real});\n'
            f'{{ x in [1b-15,1b-14] -> path - poly in {BOUND} }}\n')


def cases():
    for target in ('log1pmx','expm1mx'):
        for style in ('tight','sampled'):
            sub = ROOT / ('proofs/tight' if style == 'tight' else 'proofs')
            for mode in ('fast','off'):
                raw = (sub / f'{target}-{mode}.bin').read_bytes()
                graph = decode(raw, target)
                for slow, polynomial in enumerate(('cubic','quintic')):
                    yield f'{target}_{style}_{mode}_{polynomial}', formula(graph, slow)


def point_cases():
    """At one input, also check the final narrowing of each arithmetic path."""
    witness()
    x = literal(value(X, 32))
    for name, problem in cases():
        if not name.startswith('log1pmx_tight_'):
            continue
        answer = GOOD if name.endswith('quintic') else FAST
        y = literal(value(answer, 32))
        lines = problem.splitlines()[:2]
        lines.append('@narrow = float<ieee_32,ne>;')
        lines.append(f'{{ x in [{x},{x}] -> narrow(path) in [{y},{y}] }}')
        yield 'point_'+name, '\n'.join(lines)+'\n'


def prove():
    WORK.mkdir(exist_ok=True, parents=True)
    print(subprocess.check_output(['gappa','--version'], stderr=subprocess.STDOUT, text=True).splitlines()[0])
    print(subprocess.check_output(['coqc','--version'], text=True).splitlines()[0])
    modules = []
    generate = check = 0
    for name, problem in [*cases(), *point_cases()]:
        src, proof = WORK / (name+'.g'), WORK / (name+'.v')
        src.write_text(problem)
        start = time.monotonic()
        term = subprocess.check_output(['gappa','-Bcoq',src.name], cwd=WORK)
        mid = time.monotonic()
        need(b'Qed.' in term and not re.search(rb'\b(?:Admitted|admit|Axiom)\b',term), 'incomplete proof')
        proof.write_bytes(term)
        subprocess.run(['coqc',proof.name], cwd=WORK, check=True)
        end = time.monotonic()
        modules.append(name)
        generate += mid-start
        check += end-mid
        print(f'PASS {name} Gappa {mid-start:.6f} coqc {end-mid:.6f} seconds', flush=True)
    need(len(modules)==20 and sum(m.startswith('point_') for m in modules)==4)
    start = time.monotonic()
    subprocess.run(['coqchk','-silent',*modules], cwd=WORK, check=True)
    print(f'PASS 16 path bounds and 4 narrowings Gappa {generate:.6f} coqc {check:.6f} '
          f'coqchk {time.monotonic()-start:.6f} seconds')
    _, test = next(cases())
    bad = test.replace(BOUND, '[1,2]')
    need(test != bad)
    # Check a second, wider interval with the same input mechanism first.
    valid = test.replace(BOUND, '[-1,2]')
    subprocess.run(['gappa','-Bcoq'], input=valid, text=True, stdout=subprocess.DEVNULL, check=True)
    result = subprocess.run(['gappa','-Bcoq'], input=bad, text=True, capture_output=True)
    print('Negative control exit', result.returncode, result.stderr.strip(), flush=True)
    # Depending on interval simplification, Gappa can report either an
    # unsatisfied property or an unsuccessful contradiction search.
    refused = ('not satisfied', 'no contradiction', 'not proven', 'not verified')
    need(result.returncode > 0 and any(s in result.stderr.lower() for s in refused)
         and 'syntax error' not in result.stderr.lower(), 'expected a mathematical rejection')
    print('PASS refused false positive error interval [1,2]')


if __name__ == '__main__':
    if sys.argv[1:] == ['--show']:
        for name, problem in [*cases(), *point_cases()]:
            print('#', name)
            print(problem)
    else:
        need(not sys.argv[1:], 'use --show or no arguments')
        prove()
