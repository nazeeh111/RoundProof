"""Generate a smaller RP1 guard, or rebuild an already selected guard."""
import argparse
from pathlib import Path
import subprocess

from build import compile_one, live
from check import Session, canonical, need, verify
from check_grid import check, lower_bound
from generate import choose, emit


def specialize(name, grid):
    """Only the two parameters selected by the original search can change."""
    lower_bound(name, grid)
    numerator, radius = map(int, grid.splitlines()[0].split())
    log = name == 'log1pmx'
    (a, *_), r = choose(log)
    new_a = numerator / 2**(22 if log else 23)
    src = emit(name)
    for old, new in [(a.hex(), new_a.hex()),
                     (f'+{r}u <= {2*r}u', f'+{radius}u <= {2*radius}u')]:
        need(src.count(old) == 1, 'unexpected emitter layout')
        src = src.replace(old, new)
    return src


def generate(name, out, session):
    log = name == 'log1pmx'
    seed = round(choose(log)[0][0] * 2**(22 if log else 23))
    data = subprocess.check_output(['work/tune', name, str(seed)])
    src = specialize(name, data)
    out.mkdir(parents=True, exist_ok=True)
    (out / (name + '.grid')).write_bytes(data)
    source = out / (name + '.c')
    source.write_text(src)
    for mode in ('fast', 'off'):
        base = out / f'{name}-{mode}'
        image = Path('work/tight') / (base.name + '.dylib')
        compile_one(source, image, mode)
        raw = live(image, name)
        cert, reuse = session.prove(raw, name)
        base.with_suffix('.bin').write_bytes(raw)
        base.with_suffix('.json').write_bytes(canonical(cert))
        print(name, mode, 'bytes', len(raw), 'fallbacks', sum(row[0] for row in cert['blocks']),
              'reuse', reuse, flush=True)
    check(name, out, session)


def native(name, root, session):
    src = root / (name + '.c')
    need(src.read_text() == specialize(name, (root / (name + '.grid')).read_bytes()),
         'optimized source drift')
    for mode in ('fast', 'off'):
        base = root / f'{name}-{mode}'
        image = Path('work/tight') / (base.name + '.dylib')
        compile_one(src, image, mode)
        raw = live(image, name)
        reuse = verify(session, name, raw, base.with_suffix('.json').read_bytes())
        need(raw == base.with_suffix('.bin').read_bytes(), 'optimized entry drift')
        print('PASS loaded tight', base.name, reuse)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['generate', 'native'])
    parser.add_argument('name', choices=['log1pmx', 'expm1mx'])
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    Path('work/tight').mkdir(parents=True, exist_ok=True)
    session = Session()
    try:
        action = generate if args.action == 'generate' else native
        action(args.name, args.directory, session)
    finally:
        session.close()
