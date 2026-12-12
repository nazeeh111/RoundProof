"""Optional independent SMT checks. Fail on unknown, timeout, or broken controls."""
from pathlib import Path
import os
import subprocess
import time

solver = os.environ.get('Z3', 'z3')
print(subprocess.check_output([solver, '--version'], text=True).strip(), flush=True)
for label in ('guard', 'enclosure', 'round'):
    path = Path('lemmas') / (label + '.smt2')
    start = time.perf_counter()
    result = subprocess.run([solver, '-smt2', path], text=True, capture_output=True,
                            check=True, timeout=60)
    if result.stdout.split() != ['unsat', 'sat'] or result.stderr:
        raise RuntimeError(f'{path}: {result.stdout} {result.stderr}')
    print('PASS', path, 'unsat, control sat, seconds',
          round(time.perf_counter() - start, 5), flush=True)
