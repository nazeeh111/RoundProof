"""Trace one binary32 input after full RP1 replay. No native code is loaded."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import struct

from check import Session, decode, verify


def binary64(bits):
    return Fraction(struct.unpack(">d", bits.to_bytes(8, "big"))[0])


def binary32(value):
    return struct.pack(">f", float(value)).hex()


def trace(name, mode, bits):
    if not 0x38000000 <= bits < 0x38800000:
        raise ValueError("RP1 requires 0x38000000 <= bits < 0x38800000")
    root = Path(__file__).parent / "proofs" / f"{name}-{mode}"
    raw = root.with_suffix(".bin").read_bytes()
    session = Session()
    try:
        verify(session, name, raw, root.with_suffix(".json").read_bytes())
    finally:
        session.close()

    logcase, flags, radius, *coefficients = decode(raw, name)
    a, b, d, e = map(binary64, coefficients)
    x = Fraction(struct.unpack(">f", bits.to_bytes(4, "big"))[0])
    h = Fraction(-1 if logcase else 1, 2)

    def stage(multiplier, offset, site):
        product = x * multiplier
        if not flags & (1 << site):
            product = Fraction(float(product))
        return Fraction(float(product + offset))

    cubic = float(x * x * stage(a, h, 0))
    guard = (int.from_bytes(struct.pack(">d", cubic), "big") >> 13) & 65535
    slow = abs(guard - 32768) <= radius
    y = cubic
    if slow:
        y = float(x * x * stage(stage(stage(e, d, 1), b, 2), h, 3))
    # This decimal value is illustrative. Integer replay establishes correctness.
    with localcontext() as ctx:
        ctx.prec = 80
        u = Decimal(x.numerator) / x.denominator
        reference = ((1 + u).ln() if logcase else u.exp() - 1) - u
    print(f"PASS  {name} / {mode} / input 0x{bits:08x}")
    print(f"Cubic       0x{binary32(cubic)}")
    print(f"Guard       {guard} in [{32768-radius}, {32768+radius}] = {slow}")
    print(f"Path        {'quintic fallback' if slow else 'cubic'}")
    print(f"Return      0x{binary32(y)}")
    print(f"Reference   {reference:.22e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bits", type=lambda s: int(s, 16), nargs="?", default=0x380005A4)
    parser.add_argument("--target", choices=["log1pmx", "expm1mx"], default="log1pmx")
    parser.add_argument("--mode", choices=["fast", "off"], default="fast")
    args = parser.parse_args()
    trace(args.target, args.mode, args.bits)
