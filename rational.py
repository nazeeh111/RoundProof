"""Independent oracle. No RP1 imports, floating point, or external libraries."""
from hashlib import sha256
from math import factorial
from pathlib import Path


# x = m/2^38. P is the degree-eight polynomial for the magnitude, times D.
# The log series is alternating with decreasing terms. For exp the omitted
# sum is bounded by x^9 / (9! (1-x)). In either case |remainder| < x^9.
D = 40320 << 342
N = 1 << 23


def enclose(name, output):
    log = name == 'log1pmx'
    sign = 0x80000000 if log else 0
    coefficients = []
    for k in range(2, 9):
        c = (-1)**k * (40320 // k) if log else 40320 // factorial(k)
        coefficients.append(c << (342 - 38*k))
    a, b, c, d, e, f, g = coefficients
    digest = sha256()
    closest = 1 << 72
    closest_bits = None
    powers = 0
    for start in range(N, 2*N, 65536):
        data = bytearray()
        for m in range(start, start + 65536):
            p = ((((((g*m+f)*m+e)*m+d)*m+c)*m+b)*m+a)*m*m
            radius = 40320 * m**9
            # Find a nominal candidate from P/D. Strict cell containment
            # below is the test, even at transitions between binades.
            exponent = p.bit_length() - D.bit_length()
            if p < D >> -exponent:
                exponent -= 1
            unit = D >> (23 - exponent)
            mantissa = (p + unit//2) // unit
            if mantissa == 2*N:
                mantissa = N
                exponent += 1
                unit *= 2
            if not (-32 <= exponent <= -29 and N <= mantissa < 2*N):
                raise ArithmeticError(f'magnitude at {m:x}')
            half_down = unit // 4 if mantissa == N else unit // 2
            powers += mantissa == N
            error = p - mantissa * unit
            margin = min(half_down + error, unit//2 - error) - radius
            if margin <= 0:
                raise ArithmeticError(f'undecided at {0x38000000 + m - N:08x}')
            if (margin << 72) < closest * unit:
                closest = (margin << 72) // unit
                closest_bits = 0x38000000 + m - N
            bits = sign | ((exponent + 127) << 23) | (mantissa - N)
            data.extend(bits.to_bytes(4, 'little'))
        digest.update(data)
        output.write(data)
    print(name, 'resolved', N, 'power-of-two outputs', powers,
          f'min margin floor in 2^-72 ulps {closest} at {closest_bits:08x}',
          digest.hexdigest(), flush=True)
    return digest.hexdigest()


if __name__ == '__main__':
    root = Path('work/rational')
    root.mkdir(parents=True, exist_ok=True)
    for target in ('log1pmx', 'expm1mx'):
        dest = root / (target + '.oracle')
        with dest.with_suffix('.tmp').open('wb') as out:
            actual = enclose(target, out)
        # The expected digest never participates in picking a result.
        expected = f'{actual}  work/{dest.name}'
        if expected not in Path('results/oracles.sha256').read_text().splitlines():
            raise ValueError('MPFR stream hash mismatch')
        dest.with_suffix('.tmp').replace(dest)
