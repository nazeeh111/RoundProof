"""Record a native benchmark with pre/post hashes of every measured input."""
import hashlib
import json
from pathlib import Path
import subprocess

from check import Session, need, verify

TARGETS = ('log1pmx', 'expm1mx')
DEST = Path('work/capture')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    paths = [Path(p) for p in ('bench.c', 'check.py', 'replay.cpp', 'capture.py',
                               'vendor/log1pf.c', 'vendor/expm1f.c', 'work/replay', 'work/bench')]
    for name in TARGETS:
        paths.append(Path('work', name + '.oracle'))
        for directory in ('', 'tight'):
            for mode in ('fast', 'off'):
                base = name + '-' + mode
                paths.append(Path('work', directory, base + '.dylib'))
                for suffix in ('.bin', '.json'):
                    paths.append(Path('proofs', directory, base + suffix))
    return paths


def run():
    DEST.mkdir(exist_ok=True)
    source = ['bench.c', 'vendor/log1pf.c', 'vendor/expm1f.c']
    command = ['clang', '-O3', '-Wall', '-ffp-contract=off', *source, '-o', 'work/bench']
    subprocess.run(command, check=True)
    paths = inputs()
    before = {str(p): digest(p) for p in paths}
    expected = Path('results/oracles.sha256').read_text().splitlines()
    need(sorted(expected) == sorted(f'{before[str(p)]}  {p}' for p in paths
                                    if p.suffix == '.oracle'), 'oracle mismatch')
    session = Session()
    try:
        for p in paths:
            if p.suffix == '.bin':
                name = p.name.split('-')[0]
                verify(session, name, p.read_bytes(), p.with_suffix('.json').read_bytes())
    finally:
        session.close()
    # bench.c performs its own byte comparison at each actual call address.
    result = subprocess.run(['work/bench'], check=True, capture_output=True)
    need(before == {str(p): digest(p) for p in paths}, 'benchmark inputs changed')
    files = {'bench-bound.csv': result.stdout, 'trials-bound.csv': result.stderr}
    for file, data in files.items():
        (DEST / file).write_bytes(data)
    manifest = dict(compiler=subprocess.check_output(['clang', '--version'], text=True).splitlines()[0],
                    command=command, platform='Darwin arm64', trials=7, calls_per_trial=2097152,
                    pre_post_sha256=before, outputs={f: digest(DEST/f) for f in files})
    (DEST / 'run.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    print(result.stdout.decode(), end='')


if __name__ == '__main__':
    run()
