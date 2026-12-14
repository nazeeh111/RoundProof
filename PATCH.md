# CORE-MATH integration proposal

**Subject** Add opt-in entry-byte replay for two binary32 residual kernels

The patch adds only `support/roundproof/`. It provides a reproducible
comparison against the in-tree log1pf and expm1f routines without changing
any existing implementation, default build, exported header or ABI.
Both residuals are restricted to positive binary32 inputs in
[2⁻¹⁵, 2⁻¹⁴) under nearest-even. A production caller would need dispatch
and treatment of all other inputs. This is an experiment, with no
confirmed upstream acceptance.

## Apply and validate

Start from [the pinned mirror](https://github.com/lntue/core-math/commit/e0a3599597503f2af90311c82e2ca92dc06c789a).
Place [the Git patch](core-math-roundproof.patch) in the parent directory.

```sh
git apply --check ../core-math-roundproof.patch
git apply ../core-math-roundproof.patch
make -C support/roundproof -B freeze verify offline-change demo
git apply --reverse --check ../core-math-roundproof.patch
```

The offline checks need Python 3.10+, Make, shasum and a C++17 compiler
with 128-bit integers. To reverse the source change after review, use
`git apply --reverse` on an unchanged patch. Generated work files are
ignored. See the [included maintainer instructions](integration.md)
for native testing, MPFR, and mixed contraction cases.

## Provenance and limits

The benchmark links the pinned tree's two binary32 sources. Their Git blob IDs are

- `src/binary32/log1p/log1pf.c` — `59acff34f935b17d07d1e08bce1b5ef32c1558ad`
- `src/binary32/expm1/expm1f.c` — `3d13d0f2008e4a18e556248a0044989b20334e37`

The GitHub mirror returned these IDs. `sh patch.sh --check` reconstructs
the proposal from a fixed file list, compares it byte for byte, applies it
to a new Git tree containing those exact source blobs, checks tree identity,
and tests forward and reverse applicability. On Darwin arm64 it also
checks live entries and links the in-tree benchmark. When oracle streams
are available it runs that benchmark. See [the test log](results/patch-test.txt).

The patch includes the [original sampled demo](results/frozen/example.py)
from the recorded checkout. The [expanded trace and radius trials](README.md#reproduce-the-opening-example-offline)
belong to this standalone repository. Run `make trace-check` here to exercise
both designs. Standalone `make verify` runs that test as well. The integration
patch retains the original proof checks and its original `make demo` output.

A [separate check in the full mirror checkout](results/upstream-checkout.txt)
applied the patch at the pinned commit, regenerated the kernels and proofs,
and exercised both native and offline rejection tests on Apple Silicon.
The in-tree benchmark agreed with the independent oracle streams on all
eight generated kernels. A reverse dry run passed and the original 694
tracked files had no changes. This test covers the opt-in subtree.
We have no evidence of a run in upstream CI, a review or acceptance.
To regenerate after editing, run
`sh patch.sh --write`. It replaces the patch only after the tests pass.
