# Optional AArch64 residual experiment

These kernels compute two cancellation residuals directly. They address the
loss incurred by subtracting x from a rounded log1p or expm1. No public
entry point, header or default build depends on this directory.

The caller must supply binary32 bits 0x38000000 through 0x387fffff inclusive
in s0 with FPCR zero. The only result specified is the nearest-even binary32
value in s0 of log(1+x) − x or exp(x) − 1 − x. The generated functions have
no range checks. Never substitute them for general-purpose library routines.
All other arguments and modes, exceptions, flags and errno are out of scope.

## Review the patch

From this directory on a host with Python 3.10+, Make and Clang or GCC
supporting C++17 and 128-bit integers, run

```sh
make -B freeze verify offline-change
make demo
```

The first command recomputes every proof and exercises negative cases.
It never executes the supplied machine code. Files under fixtures/ include
two intentionally unsupported compiler outputs per target. Files suffixed
explicit contain supported instances with different bytes. A rejected
instruction sequence is outside the supported grammar. It could still be
numerically correct.

On a matching Apple Silicon host with Apple Clang 21 and Xcode, run

```sh
make regenerate change
make oracles
make bench
make mixed
```

The oracle build uses MPFR 3 or later, its development headers, and
pkg-config. The benchmark uses the in-tree binary32 functions as composition
baselines. Execute only trusted local builds. The native harness reads back
each certified entry at the same address that it calls.

See [the contract](FORMAT.md) and [the grid witnesses](GRID.md).
Integer replay, decoding, analytic tail bounds, their tools and the execution
environment are trusted. No compiler arithmetic preservation is assumed
inside an accepted extent. The loader, image initialization, function
selection, dispatch and code integrity between checks and calls remain
outside the proof. This is a test facility with a deliberately small domain.
