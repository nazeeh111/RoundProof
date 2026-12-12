"""Negative tests for grid witnesses and the tightest surviving guards."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

from check import Session, canonical, decode, need, verify
from check_grid import lower_bound


def test(name):
    base = Path('proofs/tight', name)
    grid = base.with_suffix('.grid').read_bytes()
    rows = grid.splitlines(keepends=True)
    header = rows[0].split()
    radius = int(header[1])
    for label, data in [
        ('omission', b''.join(rows[:-1])),
        ('outside', rows[0] + b'38800000\n' + b''.join(rows[2:])),
        ('false witness', rows[0] + b'38000000\n' + b''.join(rows[2:])),
        ('inflated', header[0] + f' {radius + 1}\n'.encode() + b''.join(rows[1:])),
    ]:
        try:
            lower_bound(name, data)
        except ValueError as failure:
            print('PASS  rejected', name, label, failure)
        else:
            raise AssertionError(label)

    # This is legal machine code with a consistent graph and SHA. It must
    # reach integer replay and fail there, even if the bad point rounds right.
    raw = Path(str(base) + '-fast.bin').read_bytes()
    words = list(struct.unpack('<35I', raw))
    words[10] += 1 << 5
    words[12] -= 2 << 10
    smaller = struct.pack('<35I', *words)
    graph = decode(smaller, name)
    need(graph[2] == radius - 1, 'guard mutation')
    cert = json.loads(Path(str(base) + '-fast.json').read_bytes())
    cert.update(graph=graph, sha256=hashlib.sha256(smaller).hexdigest())
    s = Session(stderr=subprocess.PIPE)
    try:
        verify(s, name, smaller, canonical(cert))
    except ValueError as error:
        need(str(error) == 'numerical obligation')
        need(s.p.wait(timeout=30) == 1 and s.p.stderr.read().strip() == 'failed obligation')
        print('PASS  rejected', name, 'radius', graph[2], error)
    else:
        raise AssertionError('smaller guard passed')
    finally:
        s.p.stdin.close()
        s.p.stdout.close()
        s.p.stderr.close()


if __name__ == '__main__':
    for name in ('log1pmx', 'expm1mx'):
        test(name)
