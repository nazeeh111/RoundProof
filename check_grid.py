"""Check a finite-grid lower bound, then require matching exhaustive RP1 proofs."""
from pathlib import Path
import sys

from check import Session, decode, need, verify


def round53(value):
    # Round a positive integer in place, retaining the original scale.
    unit = 1 << max(0, value.bit_length() - 53)
    q, rem = divmod(value, unit)
    if 2 * rem > unit or (2 * rem == unit and q % 2):
        q += 1
    return q * unit


def witness(log, numerator, q, bits):
    """Return the guard distance for a genuine risk. All products are exact."""
    need(0x38000000 <= bits < 0x38800000, 'witness outside domain')
    m = bits - 0x38000000 + 2**23
    z = m * m
    # |h + x*a| on the Q76 grid. The 45-bit (or shorter) product is exact.
    ax = (m * numerator) << (76 - 38 - q)
    y = round53(z * round53(2**75 - ax if log else 2**75 + ax))
    ulp = 1 << (y.bit_length() - 53)
    tail = y // ulp % 2**29
    dist = abs(tail - 2**28) * ulp

    # Independently reconstruct the *magnitude* of the RP1 reference.
    total = term = 2**75
    for k in range(3, 8):
        term = term * m * (k - 1 if log else 1) // (k * 2**38)
        total += -term if log and k % 2 else term
    need(dist <= abs(y - z * total) + 16 * z, 'witness has positive clearance')
    return abs(tail // 8192 - 32768)


def lower_bound(name, data):
    need(name in ('log1pmx', 'expm1mx'), 'target')
    log = name == 'log1pmx'
    q, denominator = (22, 3) if log else (23, 6)
    middle = (2**q + denominator // 2) // denominator
    need(len(data) < 2048, 'grid size')
    header, *rows = data.decode('ascii').splitlines()
    n, radius = map(int, header.split())
    need(middle - 80 <= n <= middle + 80 and 0 <= radius <= 2047, 'grid header')
    need(len(rows) == 161, 'incomplete grid')
    canonical = f'{n} {radius}\n'
    for j, row in enumerate(rows):
        bits = int(row, 16)
        candidate = middle - 80 + j
        distance = witness(log, candidate, q, bits)
        need(distance >= radius, f'insufficient lower bound at numerator {candidate}')
        canonical += f'{bits:08x}\n'
    need(canonical.encode() == data, 'grid encoding')
    # n has exactly 21 bits, hence the biased exponent is 1023 + 20 - q.
    coefficient = ((1023 + 20 - q) << 52) | ((n - 2**20) << 32)
    return coefficient, radius


def check(name, root, session):
    with (root / (name + '.grid')).open('rb') as stream:
        coefficient, radius = lower_bound(name, stream.read(2048))
    for mode, flags in [('fast', 15), ('off', 0)]:
        base = root / (name + '-' + mode)
        raw = base.with_suffix('.bin').read_bytes()
        graph = decode(raw, name)
        need(graph[1:4] == [flags, radius, coefficient], 'winner binding')
        reuse = verify(session, name, raw, base.with_suffix('.json').read_bytes())
        print('PASS', name, mode, 'radius', radius, '161 witnesses and RP1', reuse)


if __name__ == '__main__':
    s = Session()
    try:
        for target in sys.argv[1:] or ('log1pmx', 'expm1mx'):
            check(target, Path('proofs/tight'), s)
    finally:
        s.close()
