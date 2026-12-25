#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare NumPy evaluations of log(1+x)-x and exp(x)-1-x against certified RoundProof returns.

Both residuals cancel their leading bits for small x. Evaluating them in float32
loses most of the significand, and evaluating them in float64 before casting to
float32 can still be off by 1 ULP due to double rounding. This script verifies
the two tight fast RP1 records and compares three NumPy evaluations against the
return reconstructed from the verified kernel bytes:

  float32   np.log1p(x) - x or np.expm1(x) - x in float32
  float64   same expression in float64, cast to float32
  series    float64 Taylor series through x**12, cast to float32

The NumPy routes run over every binary32 input with 2**-15 <= x < 2**-14. The
certified comparison checks a fixed sample: every 1024th input, both ends of
the binade, controls, and inputs where the float64 route misses.

Run from the repository root after building the integer checker:

    g++ -O3 -std=c++17 replay.cpp -o work/replay
    python examples/numpy_residual_compare.py

The trace models the recorded entry bytes without executing them.
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from check import Session, decode, verify  # noqa: E402
from example import point  # noqa: E402

LO, END = 0x38000000, 0x38800000
STRIDE = 1024
EDGE = 64

# Inputs where float64 evaluation cast to float32 is off by 1 ULP.
KNOWN_MISSES = {
    "log1pmx": [0x3800181B, 0x38002515, 0x380085FE, 0x3844D544],
    "expm1mx": [0x38000423, 0x38002FB9, 0x38004734, 0x380171C7],
}
# Control inputs, including the README trace point 0x380005a4.
CONTROLS = [0x38000000, 0x380005A4, 0x387FFFFF]


def factorial(k):
    result = 1
    for i in range(2, k + 1):
        result *= i
    return result


def series(x, logcase):
    total = np.zeros_like(x)
    for k in range(12, 1, -1):
        if logcase:
            term = (-1.0 if k % 2 == 0 else 1.0) * x**k / k
        else:
            term = x**k / factorial(k)
        total += term
    return total


def bits_of(values):
    return np.asarray(values, dtype=np.float32).view(np.uint32)


def main():
    if not (ROOT / "work" / "replay").is_file():
        print("Build the integer checker first: g++ -O3 -std=c++17 replay.cpp -o work/replay")
        return 1

    inputs = np.arange(LO, END, dtype=np.uint32)
    x32 = inputs.view(np.float32)
    x64 = x32.astype(np.float64)
    failures = 0

    session = Session()
    try:
        for name in ("log1pmx", "expm1mx"):
            logcase = name == "log1pmx"
            base = ROOT / "proofs" / "tight" / f"{name}-fast"
            raw = base.with_suffix(".bin").read_bytes()
            cert = base.with_suffix(".json").read_bytes()
            graph = decode(raw, name)
            verify(session, name, raw, cert)
            print(f"{name}: RP1 tight fast record accepted, {END - LO} inputs")

            if logcase:
                naive = np.log1p(x32) - x32
                wide = np.log1p(x64) - x64
            else:
                naive = np.expm1(x32) - x32
                wide = np.expm1(x64) - x64
            routes = {
                "float32": bits_of(naive),
                "float64": bits_of(wide),
                "series": bits_of(series(x64, logcase)),
            }

            sample = set(range(0, END - LO, STRIDE))
            sample.update(range(EDGE))
            sample.update(range(END - LO - EDGE, END - LO))
            sample.update(b - LO for b in KNOWN_MISSES[name] + CONTROLS)
            sample = sorted(sample)

            certified = {}
            for i in sample:
                trace = point(graph, int(inputs[i]))
                returned = int(trace["recorded"]["return_bits"], 16)
                if returned != int(trace["reference_bits"], 16):
                    failures += 1
                certified[i] = returned
            index = np.array(sample)
            reference = np.array([certified[i] for i in sample], dtype=np.uint32)

            print(f"  certified sample: {len(sample)} inputs")
            for route, values in routes.items():
                wrong = int((values[index] != reference).sum())
                print(f"  {route:8s} differs from certified return: {wrong} of {len(sample)}")
            agree = int((routes["series"] == routes["float64"]).sum())
            print(
                f"  series and float64 routes agree on {agree} of {END - LO} inputs"
            )

            for b in KNOWN_MISSES[name]:
                i = b - LO
                trace = point(graph, b)
                print(
                    f"  0x{b:08x}  float32 0x{routes['float32'][i]:08x}"
                    f"  float64 0x{routes['float64'][i]:08x}"
                    f"  series 0x{routes['series'][i]:08x}"
                    f"  certified {trace['recorded']['return_bits']}"
                )
                if routes["series"][i] != certified[i]:
                    failures += 1
    finally:
        session.close()

    if failures:
        print(f"FAIL: {failures} certified comparisons disagreed")
        return 1
    print("PASS: every sampled certified return matches its reference rounding")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
