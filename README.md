# RoundProof

[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Live Interactive Proof Explorer](https://img.shields.io/badge/Live%20Interactive%20Proof%20Explorer-online-0b7285.svg)](https://nazeeh111.github.io/RoundProof/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25342925.svg)](https://doi.org/10.5281/zenodo.25342925)

**0 / 8,388,608 wrong** after repair, on each compiled AArch64 binary32 residual kernel.

RoundProof checks `log1pmx` (`log(1+x) - x`) and `expm1mx` (`exp(x) - 1 - x`)
for every binary32 input with `2⁻¹⁵ ≤ x < 2⁻¹⁴`, nearest-even, FPCR zero.
The standalone checker reads the compiled entry bytes, reconstructs the
arithmetic and guard, and accepts a certificate only when every decoded
return matches the unique binary32 rounding of the enclosed result.

**[Open the Live Interactive Proof Explorer](https://nazeeh111.github.io/RoundProof/)**
to inspect one correction, the 32 proof blocks, and the archived entry bytes.

```sh
git clone https://github.com/nazeeh111/RoundProof.git && cd RoundProof && make -B freeze verify
```

Needs Python 3.10+, Make, a SHA-256 capable `shasum`, and a Clang or GCC
C++17 compiler with 128-bit integers. Offline replay needs no network and
no numerical library.

Built by [Nazeeh Abdul-Hadi](https://nazeeh111.github.io/).

[Downloads](https://github.com/nazeeh111/RoundProof/releases) · [Paper](output/pdf/kernel-certificates.pdf) · [arXiv source](output/pdf/arxiv-source.tar.gz) · [Certificates](proofs/tight/) · [CORE-MATH patch](PATCH.md)

Zenodo concept DOI: [10.5281/zenodo.25342925](https://doi.org/10.5281/zenodo.25342925).
Version DOI: [10.5281/zenodo.25342926](https://doi.org/10.5281/zenodo.25342926).
Permanent preprint (CC BY 4.0, Dec 18, 2026): [10.6084/m9.figshare.35411080](https://doi.org/10.6084/m9.figshare.35411080).

[![For log1pmx at 0x380005a4, the cubic is 41 bins past the midpoint. The guard catches it and corrects the output from 0xb0000a9e to 0xb0000a9d.](docs/cover.svg)](https://nazeeh111.github.io/RoundProof/#inspect?target=log1pmx&style=tight&mode=fast&x=0x380005a4)

[Try skipping this fallback](https://nazeeh111.github.io/RoundProof/#inspect?target=log1pmx&style=tight&mode=fast&x=0x380005a4&r=40)
to see a one-ULP error. Then inspect the
[32 proof blocks](https://nazeeh111.github.io/RoundProof/#coverage),
[measured performance](https://nazeeh111.github.io/RoundProof/#speed)
or [matching entry bytes](https://nazeeh111.github.io/RoundProof/#proof).
The [offline explorer](explorer/) models one input at a time.
Run the checker below for an exhaustive result, or [reproduce the figure offline](#reproduce-the-opening-example-offline). The
[release files](https://github.com/nazeeh111/RoundProof/releases)
include a single-page offline copy, the paper and its source, the patch
and SHA-256 checksums.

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

## Evidence at a glance

- **A difficult input.** At [`0x3844d544`](https://nazeeh111.github.io/RoundProof/#inspect?target=log1pmx&style=tight&mode=fast&x=0x3844d544)
  the cubic rounds one ULP away from the reference. A uniform error
  interval crosses the midpoint. [Exact rational arithmetic](lemmas/midpoint.py)
  shows why, and [Gappa and Coq](results/gappa.txt) check the two
  paths separately under both contraction choices.
- **Executed code.** [Apple Silicon](results/mixed.csv) tests cover
  all 16 contraction masks per routine. On [Arm64 Linux](results/linux-arm64.txt),
  all eight reassembled entry bodies matched MPFR on every input.
  Clang 18 and GCC 13 produced 16 other layouts the checker rejected.
- **Performance.** The first M4 run measured 2.097 and 2.008 ns per
  independent call for the minimum-radius fused builds in thread CPU time.
  [Raw trials and repeats](PAPER.md) show variation and substantial
  differences between thread CPU and wall time.
- **Explorer.** Its [complete comparison](results/explorer-full.txt)
  covers 67,108,864 modeled returns and all 256 block records.
  The [listing check](results/listings.txt) reassembles every displayed
  instruction and compares the resulting bytes.

## Replay from a clean checkout

Use Python 3.10+, Make, a SHA-256 capable `shasum`, and a Clang or GCC
C++17 compiler with 128-bit integers. Allow about 300 MiB for a
two-target session. Build the integer checker from reviewed source.

```sh
git clone https://github.com/nazeeh111/RoundProof.git
cd RoundProof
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

## Trace a correction

`make demo` traces the original sampled log design after full replay.
Its guard differs from the minimum-radius design in the illustration.
Both correct the same input.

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

### Reproduce the opening example offline

Use `--style tight` for the design in the figure. The default stays
`sampled`. The trial changes only the decision for the specified input.

```sh
make work/replay
python3 example.py 380005a4 --style tight --try-radius 40
python3 example.py 3827b675 --style tight --try-radius 259 --json
```

Both commands first require a matching RP1 record for the compiled entry.
The original log guard has radius 260 in this design.

| Input | Distance in bins | Trial radius | Recorded return | Trial return | Missed risk |
| --- | ---: | ---: | --- | --- | --- |
| `0x380005a4` | +41 | 40 | `0xb0000a9d` | `0xb0000a9e` | Yes |
| `0x3827b675` | −260 | 259 | `0xb05bbd9d` | `0xb05bbd9d` | Yes |

The first trial skips a correction and moves one binary32 step. The second
gets the right bits for this input yet violates the [RP1 risk rule](FORMAT.md).
That distinction matters when shrinking the guard. A radius of 41 catches
the first input because the test is inclusive. Only the [grid argument](GRID.md)
and exhaustive replay establish the minimum for this family.

With `--json`, `rp1` binds the entry and certificate SHA-256 digests and
verified input count. `recorded` describes that entry. The optional `trial`
is **one modeled input**, always marked `certified: false`. Exit zero means
the original record and explanation checked out. Inspect the trial’s
`matches_reference` and `missed_risk` separately. A changed record or an
out-of-range request returns a nonzero exit with no trace.

The trace uses exact [rational arithmetic](https://docs.python.org/3/library/fractions.html)
to round each fused or split stage to nearest with ties to even. It compares
the midpoint distance to the *unrounded* enclosure error before presenting
the error ceiling in binary64 ULPs. The [degree-eight bound](rational.py)
also has to fit strictly between the adjacent binary32 midpoints, using
each neighbor’s actual spacing. These calculations explain a replay of
the verified bytes. No AArch64 entry is executed by the trace.

## Compare with NumPy

[`examples/numpy_residual_compare.py`](examples/numpy_residual_compare.py) checks the two tight fast records, then compares three NumPy evaluations of the same residuals with the certified returns: float32, float64 cast to float32, and a float64 Taylor series through x^12 cast to float32. The NumPy routes cover every binary32 input in the certified range. The certified comparison uses a fixed sample.

From the repository root, after building the integer checker:

```sh
g++ -O3 -std=c++17 replay.cpp -o work/replay
python3 -m pip install numpy
python3 examples/numpy_residual_compare.py
```

The script models the recorded entry bytes. It does not execute them.

## Regenerate and measure

Use Apple Silicon and the matching Xcode toolchain to regenerate the original builds.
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
| `make linux-native` | On Arm64 Linux, after `make oracles`, verify and execute the eight listings and test fresh Clang and GCC layouts. |
| `make gappa` | Generate 16 path bounds and four single-input rounding claims. Replay with Coq and reject a false control. |
| `make cross` | Freestanding AArch64 Linux ELF tests with Clang's AArch64 backend. Object text only. |
| `make matrix` | Darwin and ELF variations, including LLVM 22.1 via llvmlite 0.50.0. |
| `make compare` | Integer comparisons of always-quintic and Taylor cubic alternatives. |
| `make rational` | Independent exhaustive integer reference streams under `work/rational`. |
| `make lemmas` | Three local SMT checks and their negative controls with Z3. |
| `make evidence` | Reconcile evidence files, timing medians, input hashes and paper tables. |
| `make check-listings` | Reassemble the displayed instructions using Clang with an AArch64 backend. |
| `make check-explorer` | Check the generated offline page, cover and 69,008 one-input traces with Node 20+. |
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
retain their own notices. [Public Sans](explorer/font/OFL.txt) is
distributed under the SIL Open Font License. The patch is a proposal.
Upstream acceptance has not been confirmed.
