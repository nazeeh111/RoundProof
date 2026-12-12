"""Test requested and decoded contraction masks on the tight kernels."""
from hashlib import sha256
from pathlib import Path
import subprocess

from build import compile_one, live
from check import Session, canonical, need, verify


def source(name, flags):
    original = Path('proofs/tight', name + '.c').read_text()

    def stage(i, a, b):
        if flags & 1 << i:
            return f'__builtin_fma(x,{a},{b})'
        return f'(x*{a}+{b})'

    lines = original.splitlines()
    coef = lines[3].split('x*')[1].split()[0]
    h = '-0.5' if name == 'log1pmx' else '0.5'
    need(f'x*{coef} + ({h})' in lines[3], 'unexpected fast expression')
    lines[3] = f'    double y=z*{stage(0, coef, h)};'
    slow = stage(3, stage(2, stage(1, 'e', 'd'), 'b'), h)
    need('b+x*(d+x*e)' in lines[-4], 'unexpected slow expression')
    lines[-4] = f'        y=z*{slow};'
    return '\n'.join(lines) + '\n'


def test(name):
    root = Path('work/mixed')
    root.mkdir(parents=True, exist_ok=True)
    s = Session()
    try:
        for flags in range(16):
            base = root / f'{name}-{flags:02d}'
            src, image = base.with_suffix('.c'), base.with_suffix('.dylib')
            src.write_text(source(name, flags))
            compile_one(src, image, 'off')
            code = live(image, name)
            cert, reuse = s.prove(code, name)
            need(cert['graph'][1] == flags, 'unexpected contraction mask')
            need(reuse == ('enclosures' if flags else 'none'), 'unexpected reuse')
            record = canonical(cert)
            need(verify(s, name, code, record) == 'graph')
            if flags == 15:
                fixture = Path('fixtures', name + '-explicit')
                need(code == fixture.with_suffix('.bin').read_bytes() and
                     record == fixture.with_suffix('.json').read_bytes(),
                     'explicit FMA fixture drift')
            base.with_suffix('.bin').write_bytes(code)
            base.with_suffix('.json').write_bytes(record)
            run = subprocess.run(['work/test-loaded', name, image, base.with_suffix('.bin')],
                                 check=True, capture_output=True, text=True)
            need(run.stdout == '8388608\n', 'incomplete native comparison')
            print(name, flags, len(code), sha256(code).hexdigest(), reuse,
                  sum(row[0] for row in cert['blocks']), run.stdout.strip(), sep=',', flush=True)
    finally:
        s.close()


if __name__ == '__main__':
    print('target,flags,bytes,sha256,reuse,fallbacks,matched')
    for name in ('log1pmx', 'expm1mx'):
        test(name)
