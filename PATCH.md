# Proposed CORE-MATH change

**Subject** Add opt-in AArch64 certificate replay for two binary32 residual kernels

The patch introduces support/roundproof and a README link. It leaves the
public API, existing sources, default build and packaging unchanged. It
addresses the cancellation that remains if a caller subtracts x from a
rounded log1pf or expm1f. The experiment is confined to positive
[2⁻¹⁵, 2⁻¹⁴) in nearest-even mode. It cannot serve as a general libm entry.

The [base mirror revision](https://github.com/lntue/core-math/commit/e0a3599597503f2af90311c82e2ca92dc06c789a)
is e0a3599597503f2af90311c82e2ca92dc06c789a. From a clean checkout at
that revision with the patch in its parent directory, run

```sh
git apply --check ../core-math-roundproof.patch
git apply ../core-math-roundproof.patch
make -C support/roundproof -B verify
make -C support/roundproof native
make -C support/roundproof oracles
make -C support/roundproof bench
git apply --reverse --check ../core-math-roundproof.patch
```

Replay uses Python 3.10+ and a C++17 compiler with 128-bit integers.
The later steps require the matching Apple Silicon toolchain and MPFR.
Use git apply --reverse on unchanged patch contents to back out the source
change. Generated work files are ignored.

The patch test used the exact upstream README and the two source blobs
needed for the benchmark in a fresh Git repository. It tested forward
application, frozen hashes, offline tests, live native verification,
benchmark linkage and reverse applicability. A full upstream checkout,
integration CI, maintainer review and acceptance remain unconfirmed.
For regeneration, place the pinned upstream README.md in work/README.md
and run sh patch.sh from the standalone RoundProof directory. It checks
all three upstream blob IDs first.

The GitHub mirror provided log1pf.c (59acff34f935b17d07d1e08bce1b5ef32c1558ad)
and expm1f.c (3d13d0f2008e4a18e556248a0044989b20334e37). The patch uses
the in-tree copies. See results/patch-test.txt for the local test log.
