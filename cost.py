"""Matched wall-time measurements including generation and per-session reuse."""
from pathlib import Path
import subprocess
from time import perf_counter

from build import compile_one, live
from check import Session, canonical, need, verify
from generate import choose
from optimize import specialize


ROOT = Path('proofs/tight')
OUT = Path('work/timing')


def record(name, trial, stage, start, reuse):
    print(name, trial, stage, f'{perf_counter() - start:.9f}', reuse,
          0 if reuse == 'none' else 8388608,
          32 if reuse == 'graph' else 0, sep=',', flush=True)


def regenerate(name, expected, trial):
    start = perf_counter()
    log = name == 'log1pmx'
    seed = round(choose(log)[0][0] * 2**(22 if log else 23))
    grid = subprocess.check_output(['work/tune', name, str(seed)])
    src = OUT / f'{name}-{trial}.c'
    image = src.with_suffix('.dylib')
    src.write_text(specialize(name, grid))
    compile_one(src, image, 'off')
    raw = live(image, name)
    s = Session()
    try:
        proof, reuse = s.prove(raw, name)
    finally:
        s.close()
    need(reuse == 'none' and canonical(proof) == expected[1] and raw == expected[0],
         'regenerated split certificate drift')
    need(grid == (ROOT / (name + '.grid')).read_bytes(), 'grid drift')
    record(name, trial, 'full-off', start, reuse)


def measure(name):
    bodies = {}
    for mode in ('fast', 'off'):
        base = ROOT / f'{name}-{mode}'
        bodies[mode] = (base.with_suffix('.bin').read_bytes(),
                        base.with_suffix('.json').read_bytes())
    for trial in range(5):
        # Cold and changed split checks use exactly the same code and record.
        for sequence in [[('off', 'cold-off', 'none')],
                         [('fast', 'cold-fast', 'none'), ('off', 'changed-off', 'enclosures'),
                          ('off', 'same-off', 'graph')]]:
            s = Session()
            try:
                for mode, stage, expected in sequence:
                    start = perf_counter()
                    reuse = verify(s, name, *bodies[mode])
                    need(reuse == expected, 'unexpected reuse')
                    record(name, trial, stage, start, reuse)
            finally:
                s.close()
        regenerate(name, bodies['off'], trial)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    print('target,trial,stage,wall_seconds,reuse,centers_reused,blocks_reused')
    for target in ('log1pmx', 'expm1mx'):
        measure(target)
