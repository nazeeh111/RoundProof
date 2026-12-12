"""Exercise the standalone CLI on archived or freshly compiled target changes."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

from build import compile_one, live
from check import Session, canonical, need
from generate import emit


def exercise(name, offline):
    work = Path('work/change')
    work.mkdir(parents=True, exist_ok=True)
    src = work / (name + '.c')
    if not offline:
        src.write_text(emit(name))
    old = Path('proofs', name + '-fast')
    expected = json.loads(old.with_suffix('.json').read_bytes())
    cases = [('original', [], ''), ('armv8', ['-mcpu=generic'], 'unsupported instruction graph'),
             ('O0', ['-O0'], 'extent')]
    for label, extra, reason in cases:
        image = work / f'{name}-{label}.dylib'
        archived = Path('fixtures', f'{name}-{label}.bin') if extra else old.with_suffix('.bin')
        if offline:
            raw = archived.read_bytes()
        else:
            compile_one(src, image, 'fast', extra)
            raw = live(image, name)
            need(raw == archived.read_bytes(), f'{name} {label} compiler drift')
        digest = hashlib.sha256(raw).hexdigest()
        candidate = image.with_suffix('.bin')
        record = image.with_suffix('.json')
        candidate.write_bytes(raw)
        if extra:
            # Update the digest deliberately. Mere staleness must not be the reason.
            record.write_bytes(canonical(dict(expected, sha256=digest)))
        else:
            session = Session()
            try:
                fresh, reuse = session.prove(raw, name)
            finally:
                session.close()
            record.write_bytes(canonical(fresh))
            need(reuse == 'none' and record.read_bytes() == old.with_suffix('.json').read_bytes(),
                 'regeneration mismatch')
        result = subprocess.run([sys.executable, 'check.py', name, candidate, record],
                                capture_output=True, text=True)
        print(name, label, len(raw), digest, result.returncode,
              (result.stdout + result.stderr).strip(), flush=True)
        if not extra:
            need(result.returncode == 0 and digest == expected['sha256'], 'baseline drift')
        else:
            need(digest != expected['sha256'], 'no compiler change')
            need(result.returncode == 1 and result.stderr.strip() == 'REJECT ' + reason,
                 'expected compiler-change rejection')


if __name__ == '__main__':
    need(sys.argv[1:] in ([], ['--offline']), 'usage: change.py [--offline]')
    for name in ('log1pmx', 'expm1mx'):
        exercise(name, bool(sys.argv[1:]))
