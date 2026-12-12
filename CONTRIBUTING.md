# Contributing to RoundProof

Start with `make -B freeze verify demo`. The archived instruction streams
are data files. You can review and replay them on a non-Arm host.
Only load binaries you built yourself from reviewed code.

A change to the checker should explain which instruction sequence or
arithmetic obligation it affects. Include a reproducer, the expected
acceptance or rejection, and a regression test. For a new code layout,
include the bytes, disassembly, compiler version, flags and target.
Avoid silently widening the accepted instruction grammar. Changes to the
domain or proof semantics belong in a new format version.

For a suspected numerical error, report the routine, input bits, rounding
mode, expected and observed output bits, and the certificate and code hashes.
Please include a minimal reproduction in a GitHub issue. For a compiler
regression, include the first rejected build and the last accepted build.

Run `make native` on a matching Darwin arm64 host to compare actual entry
bytes. Rebuild the independent enclosures with `make oracles`, then run
`make bench`. Report timing variation and hardware alongside any performance
claim. A faster implementation must pass the same numerical checks.

## Changes to the explorer

Edit the files in [explorer](explorer/), run `make explorer check-explorer`
and include the generated `docs/` changes. Browser checks cover four screen
sizes and write screenshots under `work/screens/`. Changes to a trace must
also pass `node explorer/test.cjs --oracles` against fresh MPFR streams.
The UI is a separate model. Keep single-input simulations distinct from
the archived exhaustive evidence and leave the frozen RP1 inputs alone.
