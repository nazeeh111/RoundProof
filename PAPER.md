# Checking Correct Rounding in Compiled Binary32 Residual Kernels

[Read the paper](output/pdf/kernel-certificates.pdf) · [LaTeX source](paper/main.tex) · [Self-contained arXiv archive](output/pdf/arxiv-source.tar.gz)

The single paper is unbranded. It contains the question, audit, proof
argument, experiments and bibliography. The archive includes only four
LaTeX files. There are no external figures, bibliography downloads or
shell-escape requirements. `make paper` checks the recorded data, packs
the files and compiles a new extraction of that archive. No arXiv
submission or upstream acceptance is implied. The delivered PDF was rendered
from the archive and all 12 pages were visually checked. With an existing
local Tectonic bundle directory, set `TECTONIC_LOCAL_BUNDLE` to that
directory for a network-free build. A copy of the typesetting system is
not included in the archive.

## Target selection

We audited [CORE-MATH](https://core-math.gitlabpages.inria.fr/), the
[RLIBM catalog](https://github.com/rutgers-apl/The-RLIBM-Project) and
[RLibm-MultiRound](https://arxiv.org/abs/2504.07409) for the requested
residual and proof boundary. Ordinary log1p and expm1 cannot recover
precision discarded before subtracting x. We found no matching residual
entry with final-code replay in these sources. The incomplete-gamma
application is documented by [Mächler](https://cran.r-project.org/web/packages/DPQ/vignettes/log1pmx-etc.pdf)
and [R's numerical library](https://github.com/wch/r-source/blob/trunk/src/nmath/pgamma.c).
This is a bounded gap in the audited material. There is no general
novelty claim.

The paper compares [Gappa](https://arxiv.org/abs/0801.0523),
[FloVer](https://cakeml.org/fmcad18.pdf),
[FloatLib](https://arxiv.org/abs/2609.19352),
[Ziv](https://arxiv.org/abs/2611.30346),
[CompCert](https://compcert.org/doc/) and
[s2n-bignum](https://github.com/awslabs/s2n-bignum) by what each checks.
We did not run an equivalent end-to-end proof in those systems or time
an RLIBM residual. We measured independent MPFR and rational enclosures,
local SMT obligations, concrete libraries, full regeneration and reuse.
We also generated and checked the more limited Gappa statements described
below.

## Two levels of proof

For [the input `0x3844d544`](https://nazeeh111.github.io/RoundProof/#inspect?target=log1pmx&style=tight&mode=fast&x=0x3844d544),
a uniform binary64 error bound of 2⁻⁷⁸ around the real quintic spans a
binary32 midpoint. Run `python3 lemmas/midpoint.py` to recompute the gap
as an exact rational number. The cubic selects bin 32,871. The guard
takes the quintic and changes the answer from `0xb097560c` to `0xb097560b`.

[The Gappa input generator](lemmas/gappa.py) recovers the coefficients
and contraction decisions from the eight archived bodies. On Ubuntu 24.04
install `gappa`, `coq` and `libcoq-gappa`. Run the following in the root.

```sh
python3 lemmas/gappa.py --show
make gappa
```

The [recorded run](results/gappa.txt) generated 16 bounds on binary64
evaluation relative to the stored polynomials and four single-input
results after binary32 conversion. The `.g` and `.v` files
are regenerated under `work/gappa`. The
[Gappa Coq backend](https://gappa.gitlabpages.inria.fr/gappa/invoking.html)
emits scripts for `coqc` and `coqchk` checks the resulting modules.
The experiment trusts statement generation. Coq does not establish the
analytic reference, branch decoding or correctness of the whole verifier.

## Native Linux reproduction

On little-endian Arm64 Linux use Clang with an AArch64 backend, GNU
C++20, binutils, Make, Python 3.10+, shasum, pkg-config and the MPFR
development package. Run `ORACLE_BITS=192 make oracles` and then
`make -B freeze linux-native` on a trusted checkout. The
[native job](results/linux-arm64.txt) tested the reassembled archived
bodies on the machine at the addresses actually called. It checked the
symbol extent and entry bytes and read FPCR before the first call.
The eight listings produced 67,108,864 matching returns. For the 12 new
Clang C and four GCC C++20 layouts the grammar rejected the instructions
before execution. We draw no accuracy conclusion about those layouts.
The original [ELF matrix](results/cross.txt) inspected objects only.

## Evidence guide

| Question | Data and reproduction |
|---|---|
| Which bodies round correctly? | [Primary](proofs/) and [minimum-radius](proofs/tight/) records, [live tests](results/native.txt), [regeneration](results/regenerate.txt), [undefined-behavior sanitizer](results/ubsan.txt) |
| What changed after compilation? | [Compiler matrix](results/matrix.txt), [ELF cases](results/cross.txt), [all contraction masks](results/mixed.csv), [failure fixtures](fixtures/) |
| Does reuse hide arithmetic changes? | [Five-trial timings](results/cost.csv), [session regression tests](session_test.py) and [guard mutations](grid_test.py) |
| Do independent enclosures agree? | [192-bit MPFR](results/mpfr-modern.txt), [160-bit MPFR](results/mpfr-repeat.txt), [rational bounds](results/rational.txt) and [hashes](results/oracles.sha256) |
| What was measured? | [Run one](results/bench-tight.csv) and [trials](results/trials-tight.csv), [repeat](results/bench-tight-repeat.csv) and [trials](results/trials-tight-repeat.csv), [captured run](results/run.json) and [trials](results/trials-bound.csv) |
| Does the offline interface agree? | [Sampled traces](results/explorer-check.txt), [full replay](results/explorer-full.txt) and [reassembled listings](results/listings.txt) |
| Can the checks be challenged? | [Integer, guard and enclosure controls](lemmas/), [solver results](results/lemmas.txt), [timed-out attempts](results/solver-limits.txt) and [invalid certificates](negative.py) |

The two benchmark runs in the paper use the same M4 and seven trials per method.
Independent and chained call times include the harness. The first two
runs predate the per-run hash manifest. An additional run verifies
the same accuracy counts with hashes before and after execution. The [host record](results/host.txt) links the machine and source versions to that manifest. [Disassembly](results/generic-arm.txt) shows the early guard constant in the rejected layouts.
Changing the loaded pointer, caller or compiler requires live rechecking.
The clocks are separate because scheduling inflated wall times substantially.

The 160-bit repeat used the original oracle at revision
`b58f5d56d5da82225fe86708d06b338744dc9ffb`, where precision was a
literal in the initializer. A [further run](results/mpfr-legacy.txt)
with the current [oracle](oracle.c) records its 160-bit precision and
reproduces both hashes. The standard new build uses
MPFR headers and rounds MPFR endpoints directly to binary32. Set
`ORACLE_BITS=192` for the higher precision run. Two optional reproduction
paths use the exact LP64 library layouts present on the experiment host.
`MPFR_DIR` selects the legacy 2.4.2 library directory. With
`MPFR422_LP64=1`, `work/lib` must resolve the 4.2.2 build's
`libmpfr.6.dylib` and `libgmp.10.dylib`. Both modes check the version.
No external runtime is redistributed. Use the normal header build elsewhere.

`results/bench.csv`, `bench-repeat.csv`, `timing.txt` and `mpfr.txt` in
the same directory preserve earlier measurements of the original design.
The prior frozen checker is an archival artifact. Run the top-level
checker. The logged compiler settings, mixed builds and host timings
describe the recorded experiment and may vary with other toolchains.
