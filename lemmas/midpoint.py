"""Exact separation between a uniform bound and one-input rounding."""
from fractions import Fraction as F
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check import decode, need

X, GOOD, FAST = 0x3844d544, 0xb097560b, 0xb097560c


def power(n):
    return F(2)**n


def value(bits, width):
    fraction, exponent = (23, 8) if width == 32 else (52, 11)
    sign = -1 if bits >> (width-1) else 1
    m = (1 << fraction) + (bits & ((1 << fraction)-1))
    field = (bits >> fraction) & ((1 << exponent)-1)
    need(0 < field < (1 << exponent)-1)
    return sign * m * power(field - (1 << (exponent-1)) + 1 - fraction)


def literal(v):
    q = v.denominator.bit_length()-1
    need(v.denominator == 1 << q)
    return f'{v.numerator}b{-q}'


def witness():
    x = value(X, 32)
    truth = sum((-1)**(i+1) * x**i / i for i in range(2, 9))
    good = value(GOOD, 32)
    lower = (good + value(FAST, 32))/2
    upper = (good + value(GOOD-1, 32))/2
    # Alternating log tail after the eighth term is less than x^9.
    need(lower < truth-x**9 < truth+x**9 < upper, 'reference not in claimed cell')
    for mode in ('fast','off'):
        data = (ROOT/f'proofs/tight/log1pmx-{mode}.bin').read_bytes()
        graph = decode(data, 'log1pmx')
        need(graph[1] == (15 if mode == 'fast' else 0))
        a, b, d, e = (value(n, 64) for n in graph[3:])
        approx = x*x*(F(-1,2)+x*(b+x*(d+x*e)))
        gap = (approx-lower) * (1 << 78)
        need(F(9067,10000) < gap < F(9068,10000), 'gap outside claimed range')
        need(approx-power(-78) < lower < approx+power(-78))
        # The fast product is exact here. Round the two remaining stages
        # directly as rationals. Python round(Fraction) uses ties to even.
        need((a*x).numerator.bit_length() <= 53)
        h = F(-1,2) + a*x
        need(F(-1,2) < h < F(-1,4))
        rounded_h = round(h*(1<<54))*power(-54)
        y = x*x*rounded_h
        need(-power(-29) < y < -power(-30))
        sig = round(-y*(1<<82))
        guard = (sig >> 13) & 0xffff
        need(guard == 32871 and abs(guard-32768) <= graph[2])
        need(round(F(sig,1<<29))*power(-53) == -value(FAST,32))
    return gap


if __name__ == '__main__':
    gap = witness()
    print(f'PASS x={X:08x} cubic={FAST:08x} bin=32871 target={GOOD:08x}')
    print('PASS 2^78 * (P5 - lower midpoint) =', gap)
    print('PASS strict gap between 0.9067 and 0.9068, uniform interval crosses')
