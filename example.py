"""Trace one binary32 input after exhaustive RP1 replay. No entry bytes are executed."""

import argparse
import hashlib
import json
import struct
from decimal import Decimal, localcontext
from fractions import Fraction
from math import factorial
from pathlib import Path

from check import Session, decode, need, verify
from check_grid import lower_bound

ROOT = Path(__file__).resolve().parent
LO, END = 0x38000000, 0x38800000


def binary64(bits):
    return Fraction(struct.unpack(">d", bits.to_bytes(8, "big"))[0])


def _rn(value, precision):
    """Round an exact dyadic to a normal significand, nearest with ties to even."""
    need(value.denominator & (value.denominator - 1) == 0, "expected a dyadic value")
    shift = value.numerator.bit_length() - precision
    if shift <= 0:
        return value
    unit = 1 << shift
    return Fraction(round(Fraction(value.numerator, unit)) * unit, value.denominator)


def binary32(value):
    # The explicitly rounded normal result is exactly representable in binary64.
    return struct.pack(">f", float(_rn(Fraction(value), 24))).hex()


def _magnitude(bits):
    return Fraction(struct.unpack(">f", bits.to_bytes(4, "big"))[0])


def _reference(x, m, logcase, cubic):
    """Reconstruct the RP1 enclosure and check it against a separate Taylor bound."""
    center = term = 1 << 75
    for k in range(3, 8):
        term = term * m * (k - 1 if logcase else 1) // (k << 38)
        center += -term if logcase and k % 2 else term
    low, high = ((center + delta) * m * m for delta in (-16, 16))
    scale = 1 << 152
    target = int(binary32(Fraction(low, scale)), 16)
    need(target == int(binary32(Fraction(high, scale)), 16), "RP1 endpoints disagree")

    # rational.py bounds the degree-eight remainder by x**9 throughout this
    # binade. Compare strict midpoints on both sides, even at a power of two.
    poly = sum(
        x**k * (Fraction((-1) ** k, k) if logcase else Fraction(1, factorial(k)))
        for k in range(2, 9)
    )
    nominal = _magnitude(target)
    left = (nominal + _magnitude(target - 1)) / 2
    right = (nominal + _magnitude(target + 1)) / 2
    need(left < poly - x**9 and poly + x**9 < right, "independent reference cell undecided")

    scaled = abs(cubic) * scale
    need(scaled.denominator == 1, "unexpected cubic precision")
    y = scaled.numerator
    unit = 1 << (y.bit_length() - 53)
    tail = (y // unit) % (1 << 29)
    distance = abs(tail - (1 << 28))
    error = max(abs(y - low), abs(y - high))
    bits = target | (0x80000000 if logcase else 0)
    return {
        "reference_bits": f"0x{bits:08x}",
        "guard_bin": tail >> 13,
        "midpoint_distance_ulps": distance,
        "error_ceiling_ulps": (error + unit - 1) // unit,
        # Compare the unrounded bound. Its displayed ceiling may be larger.
        "risk": distance * unit <= error,
    }


def point(graph, bits, trial_radius=None):
    """Model one input only. This function alone does not certify a graph."""
    need(type(bits) is int and LO <= bits < END, "RP1 requires 0x38000000 <= bits < 0x38800000")
    need(
        trial_radius is None or (type(trial_radius) is int and 0 <= trial_radius <= 2047),
        "trial radius must be an integer in 0..2047",
    )
    logcase, flags, radius, *coefficients = graph
    a, b, d, e = map(binary64, coefficients)
    m = bits - LO + (1 << 23)
    x = Fraction(m, 1 << 38)
    h = Fraction(-1 if logcase else 1, 2)

    def stage(multiplier, offset, site):
        product = x * multiplier
        if not flags & (1 << site):
            product = _rn(product, 53)
        return _rn(product + offset, 53)

    cubic = _rn(x * x * stage(a, h, 0), 53)
    evidence = _reference(x, m, logcase, cubic)
    delta = evidence["guard_bin"] - 32768

    def path(r):
        slow = abs(delta) <= r
        result = cubic
        if slow:
            result = _rn(x * x * stage(stage(stage(e, d, 1), b, 2), h, 3), 53)
        returned = "0x" + binary32(result)
        return {
            "radius": r,
            "fallback": slow,
            "return_bits": returned,
            "missed_risk": evidence["risk"] and not slow,
            "matches_reference": returned == evidence["reference_bits"],
        }

    actual = path(radius)
    need(actual["matches_reference"] and not actual["missed_risk"], "trace disagrees with RP1")
    result = {
        "input": f"0x{bits:08x}",
        "block_index": (bits - LO) >> 18,
        "cubic_bits": "0x" + binary32(cubic),
        "bin_delta": delta,
        **evidence,
        "recorded": actual,
    }
    if trial_radius is not None:
        result["trial"] = {**path(trial_radius), "scope": "one modeled input", "certified": False}
    return result


def verified_trace(session, name, mode, bits, *, style="sampled", trial_radius=None):
    need(name in ("log1pmx", "expm1mx") and mode in ("fast", "off"), "target or mode")
    need(style in ("sampled", "tight"), "style")
    folder = ROOT / "proofs"
    if style == "tight":
        folder /= "tight"
    base = folder / f"{name}-{mode}"
    raw, cert = base.with_suffix(".bin").read_bytes(), base.with_suffix(".json").read_bytes()
    graph = decode(raw, name)
    need(graph[1] == (15 if mode == "fast" else 0), "contraction mode mismatch")
    if style == "tight":
        coefficient, radius = lower_bound(name, (folder / f"{name}.grid").read_bytes())
        need(graph[2:4] == [radius, coefficient], "grid selection mismatch")
    report = point(graph, bits, trial_radius)
    verify(session, name, raw, cert)
    return {
        "schema": "roundproof.trace/1",
        "target": name,
        "mode": mode,
        "style": style,
        "rp1": {
            "entry_sha256": hashlib.sha256(raw).hexdigest(),
            "certificate_sha256": hashlib.sha256(cert).hexdigest(),
            "verified_inputs": END - LO,
        },
        **report,
    }


def trace(name, mode, bits, *, style="sampled", trial_radius=None, as_json=False):
    session = Session()
    try:
        data = verified_trace(session, name, mode, bits, style=style, trial_radius=trial_radius)
    finally:
        session.close()
    if as_json:
        print(json.dumps(data, indent=2))
        return
    actual = data["recorded"]
    guard, radius, slow = data["guard_bin"], actual["radius"], actual["fallback"]
    with localcontext() as ctx:
        ctx.prec = 80
        u = Decimal(bits - LO + (1 << 23)) / (1 << 38)
        reference = ((1 + u).ln() if name == "log1pmx" else u.exp() - 1) - u
    print(f"PASS  {name} / {mode} / input 0x{bits:08x}")
    print(f"Cubic       {data['cubic_bits']}")
    print(f"Guard       {guard} in [{32768 - radius}, {32768 + radius}] = {slow}")
    print(f"Path        {'quintic fallback' if slow else 'cubic'}")
    print(f"Return      {actual['return_bits']}")
    print(f"Reference   {reference:.22e}")
    print(f"RP1         {style} / {END - LO:,} inputs / block {data['block_index'] + 1} of 32")
    print(f"Midpoint    {data['bin_delta']:+d} bins / risk {data['risk']}")
    if "trial" in data:
        trial = data["trial"]
        print(
            f"Trial only  radius {trial_radius}, {'quintic' if trial['fallback'] else 'cubic'} "
            f"returns {trial['return_bits']}"
        )
        print(
            f"One input   matches reference {trial['matches_reference']} / missed risk {trial['missed_risk']}"
        )
        print("Only the recorded design is covered by this RP1 check.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "bits",
        type=lambda s: int(s, 16),
        nargs="?",
        default=0x380005A4,
        help="binary32 hex in [38000000,38800000)",
    )
    parser.add_argument("--target", choices=["log1pmx", "expm1mx"], default="log1pmx")
    parser.add_argument("--mode", choices=["fast", "off"], default="fast")
    parser.add_argument(
        "--style",
        choices=["sampled", "tight"],
        default="sampled",
        help="recorded design, default sampled",
    )
    parser.add_argument(
        "--try-radius", type=int, help="model one alternative radius (0..2047) on this input"
    )
    parser.add_argument(
        "--json", action="store_true", help="emit a trace with the verified artifact hashes"
    )
    args = parser.parse_args()
    try:
        if not (ROOT / "work/replay").is_file():
            parser.error("Build the trusted integer checker first with make work/replay")
        trace(
            args.target,
            args.mode,
            args.bits,
            style=args.style,
            trial_radius=args.try_radius,
            as_json=args.json,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
