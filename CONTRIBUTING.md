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

## Preparing a release

From a reviewed, clean Git checkout, run `python3 .github/package.py v0.1.0`
with the desired version. The ZIP uses the commit timestamp in UTC and
stores each tracked blob verbatim. The other downloads and SHA256SUMS
appear in the same directory under `work/`. Compare an existing GitHub
release against an independent local build with

```sh
gh api repos/nazeeh111/RoundProof/releases/tags/v0.1.0 > work/remote.json
python3 .github/package.py v0.1.0 --verify work/remote.json
```

The repository owner's manual **Stage release assets** workflow accepts a
draft ID, its tag and the full main SHA. It checks the revision and replay,
attaches only missing files, and verifies every uploaded size and digest.
It never publishes, overwrites an asset or moves a tag. Publication is
a separate maintainer action after reviewing the build and release notes.
