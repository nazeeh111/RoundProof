# RoundProof

**Check the instructions that round the answer.** RoundProof generates
short binary32 residual kernels, reads back their AArch64 entry bytes,
and certifies every return in one input binade. A standalone checker
reconstructs the arithmetic and branch directly from those bytes.

[Technical paper](output/pdf/kernel-certificates.pdf) · [arXiv source](output/pdf/arxiv-source.tar.gz) · [Proofs](proofs/tight/) · [CORE-MATH patch](PATCH.md)

## Scope

**Only binary32 inputs 2⁻¹⁵ ≤ x < 2⁻¹⁴, nearest-even, FPCR zero.**
The caller must check the range before calling. Both zeros, negative
values, subnormals, the upper endpoint, other binades, infinities and
NaNs are excluded. No claims cover other modes, flags or errno.
Only the bits returned in s0 are certified.

| Target | Mathematical value | Wrong if cubic alone | Fallback calls | Wrong after repair |
|---|---|---:|---:|---:|
| `log1pmx` | log(1+x) − x | 19,934 | 67,401 (0.8035%) | 0 / 8,388,608 |
| `expm1mx` | exp(x) − 1 − x | 3,252 | 11,023 (0.1314%) | 0 / 8,388,608 |

These are the minimum-radius designs. A cubic handles the usual case.
If its low significand bits are too close to a rounding boundary, a
quintic supplies two more terms. Arithmetic stays in binary64 until one
binary32 conversion. A [separate witness check](GRID.md) proves the
smallest admissible symmetric radius on the specified 161-point
coefficient grid. Throughput depends on the caller and machine.

## Verify without running a kernel

Use Python 3.10+, Make, a SHA-256 capable `shasum`, and a Clang or GCC
C++17 compiler with 128-bit integers. Allow about 300 MiB for a
two-target session. Build the integer checker from reviewed source.

```sh
make -B freeze verify
make offline-change
make demo
```

Offline replay requires no network or numerical library. It covers
eight primary records, supported alternative compiler layouts, stale
and invalid records, and guards one bin too small. To check a single
record, supply the intended target independently.

```sh
python3 check.py log1pmx proofs/tight/log1pmx-fast.bin proofs/tight/log1pmx-fast.json
```

A successful command exits zero. `make offline-change` regenerates the
sampled certificates from the accepted instruction streams. It then
requires rejection of **real compiler outputs with updated digests**.
The generic Arm body is still 140 bytes, but a guard instruction moved.
The unoptimized body is too long. The wrapper succeeds only when the
standalone checker fails as expected.

## Follow one bit

`make demo` traces the original sampled log design after full replay.

```text
PASS  log1pmx / fast / input 0x380005a4
Cubic       0xb0000a9e
Guard       32785 in [32422, 33114] = True
Path        quintic fallback
Return      0xb0000a9d
```

Try `python3 example.py 387fffff --target expm1mx --mode off` for a
split, short-path example. The printed decimal is illustrative.
[Integer replay](replay.cpp) encloses the mathematical result for every input.

## Regenerate and measure

Use Apple Silicon and the matching Xcode toolchain for live tests.
The published builds used Apple Clang 21.0.0 on macOS 27.2.1.
Load only trusted local builds. Run targets sequentially in a clean tree.

```sh
make regenerate   # regenerate both designs into work/ and compare all files
make change       # compile, reissue a record and require two actual rejections
make native       # verify pointers from newly linked single-entry libraries
make oracles      # MPFR 3+, development headers, pkg-config
make record       # replay, measure, and save CSVs and hashes under work/capture
make mixed        # 16 contraction masks per target, every native return checked
make timing       # five matched cold, changed, reused and full trials
```

Other experiments have separate prerequisites.

| Command | Result |
|---|---|
| `make cross` | Freestanding AArch64 Linux ELF tests with Clang's AArch64 backend. Object text only. |
| `make matrix` | Darwin and ELF variations, including LLVM 22.1 via llvmlite 0.50.0. |
| `make compare` | Integer comparisons of always-quintic and Taylor cubic alternatives. |
| `make rational` | Independent exhaustive integer reference streams under `work/rational`. |
| `make lemmas` | Three local SMT checks and their negative controls with Z3. |
| `make evidence` | Reconcile evidence files, timing medians, input hashes and paper tables. |
| `make paper` | Build the source archive and compile its extracted contents with pdfLaTeX or Tectonic. |

`CROSS_CC` and `Z3` may point to specific executables. `make bench` runs
the benchmark without the additional manifest. [Experiment notes](PAPER.md)
specify precision, controls, and claims. [Contribution instructions](CONTRIBUTING.md)
describe how to evaluate a changed compiler.

## What must be trusted

The [RP1 contract](FORMAT.md) fixes the targets, ABI, rounding semantics,
instruction grammar and block layout. The verifier always decodes anew.
Different arithmetic reruns all execution checks. Only the same target's
reference centers survive such a change. Identical graphs reuse all 32
blocks inside a process. Every new byte string still needs its own record.

Correctness depends on the enclosure argument, decoder, integer checker,
their runtimes and compiler, and the stated machine model. Live use also
trusts loading, symbol identity, byte readback, stable code and FP state.
No source translation step has to preserve the intended arithmetic inside
an accepted body. Execution outside that extent is beyond the guarantee.
The checker has no machine-checked soundness proof.

The original code is MIT licensed. [Vendored CORE-MATH files](vendor/)
retain their own notices. The patch is a local proposal with no confirmed
upstream acceptance.
