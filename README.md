# RoundProof

**Does this machine code round correctly?** RoundProof generates small
floating-point kernels and checks their final AArch64 instructions. You can
replay the proof on another CPU without executing the kernel.

[Technical paper](PAPER.md) · [Frozen RP1 format](FORMAT.md) · [Machine code and certificates](proofs/)

## See a one-bit error

From the project root, run `make demo` with Python 3.10+, Make and a GCC
or Clang C++17 compiler supporting 128-bit integers. The checker first
verifies the entire input range, then the example traces one input.

```text
PASS  log1pmx / fast / input 0x380005a4
Cubic       0xb0000a9e
Guard       32785 in [32422, 33114] = True
Path        quintic fallback
Return      0xb0000a9d
```

Here the cubic lands on the wrong side of a binary32 rounding boundary.
The guard catches it and adds two polynomial terms. Try
`python3 example.py 387fffff --target expm1mx --mode off` to follow a
point that stays on the short path.

## What RP1 covers

**Only 2⁻¹⁵ ≤ x < 2⁻¹⁴, binary32, nearest with ties to even, FPCR zero.**
The caller checks the range. The proof covers the bits returned in s0.
It excludes flags, errno, other modes and all inputs outside that interval.

| Function | Exact value | Fallback | Errors after fallback |
|---|---|---:|---:|
| `log1pmx` | log(1+x) − x | 1.0660% | 0 / 8,388,608 |
| `expm1mx` | exp(x) − 1 − x | 0.1405% | 0 / 8,388,608 |

Each row holds for both supplied builds. The [decoder](check.py) recovers
the polynomial, contraction choices and branch condition from the bytes.
The [integer checker](replay.cpp) independently encloses each mathematical
result and compares both endpoints with the decoded return. A compiler
change can trigger a fresh proof or a rejection. The checker itself remains
part of the [trusted base](PAPER.md#identity-and-trust-boundary).

## Replay without executing a kernel

Use Python 3.10+, make and a Clang or GCC C++17 compiler with 128-bit integers.
Build the checker from reviewed source in a clean directory. Allow about
300 MiB for two targets. No network, numerical libraries or generator required.

```sh
make -B verify
python3 check.py log1pmx proofs/log1pmx-fast.bin proofs/log1pmx-fast.json
make freeze
```

Expect four verified kernels and `PASS  34 negative tests`.
Success requires exit status zero. A PASS binds only the supplied bytes and
external target. Never load an untrusted dylib to obtain those bytes.

## Regenerate and reproduce

On Apple Silicon with Xcode and a matching Clang installation, run from this directory.

```sh
make native                 # rebuild, check live pointers against saved proofs
make compare                # integer analysis of two alternative polynomials
make oracles                # MPFR development files and pkg-config required
make bench                  # verifies oracle hashes, compares live bytes again
make timing                 # five replay and regeneration trials
make matrix                 # optional llvmlite with LLVM 22 and native asm parser
```

The archived experiment used an LP64 MPFR 2.4.2 shared library and no headers.
Only for that ABI, set MPFR_DIR to the directory containing libmpfr and libgmp
before running make oracles. Use the default header-based build elsewhere.
The benchmark consumes little-endian binary32 oracle streams. Their hashes
are in results/oracles.sha256. Timing results depend on the host.

To generate one source, use `python3 generate.py log1pmx work/candidate.c`
after creating work/. **make regenerate replaces proofs/** for both targets.
Use a scratch copy when evaluating a compiler change. Review changes and
rerun make native and make bench before adoption. A changed supported graph
requires a new exhaustive replay. Unsupported instructions fail closed.
The fixed negative fixtures target the included Clang layouts.

Read [the paper](PAPER.md) for the audit, proof, measurements and trust
boundary, and [RP1](FORMAT.md) for the frozen interface. The reference
implementation is MIT licensed. CORE-MATH source files retain their own notices.

## Evidence and contributions

- [Measurements](results/bench.csv) and [repeat run](results/bench-repeat.csv)
- [Compiler matrix](results/matrix.txt) and [proof reuse](results/timing.txt)
- [Independent MPFR run](results/mpfr.txt) and [adversarial fixtures](negative.py)
- [Proposed CORE-MATH patch](PATCH.md) and [contributor guide](CONTRIBUTING.md)

The CORE-MATH patch is an opt-in proposal. It has no confirmed upstream acceptance.
