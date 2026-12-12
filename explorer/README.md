# Proof explorer

[Open the inspector](https://nazeeh111.github.io/RoundProof/) or open
[the generated HTML](../docs/index.html) in a modern browser. The page
carries all eight RP1 records, the raw bytes, two measurement tables,
the typeface and the trace program. Calculations, comparisons and downloads
work offline. Links to the repository and paper open GitHub.

## Start with one correction

1. With `log1pmx`, Minimum and Fused selected, enter `0x380005a4`.
   The cubic reaches bin 32,809, 41 bins beyond the midpoint. The
   compiled guard includes every offset from −260 through +260.
2. Choose **Try skipping this fallback**. The radius drops to 40.
   The cubic now returns `0xb0000a9e` instead of `0xb0000a9d`.
   The simulation applies to this one input. The replay table always
   reports the selected archived build.
3. Reset and choose **Guard edge**. The radius-259 simulation omits
   a required risk even though the cubic rounds correctly there.
   A boundary risk and a wrong rounding are different events.
4. In **Coverage**, select a block and trace a correction. In
   **Certificate**, download the matching `.bin` and `.json`, or
   compare a raw entry body locally. A digest or byte match alone
   cannot validate the proof. Copy the indicated command to run
   the [independent checker](../check.py).

The arrow controls step by one encoding. Press Enter to submit edited
bits or Escape to restore the last trace. **Copy case link** preserves
the selected build, input and view, including a simulated radius on the
inspector. **Benchmarks** switches between thread CPU and wall time.
The figures come from the [additional measured run](../results/run.json)
and [proof reuse trials](../results/cost.csv). See the
[experiment notes](../PAPER.md) for the two runs in the paper.

## Rebuild and check

Use Python 3.10+, Node 20+ and Make from the repository root. The site
has no runtime package dependencies, analytics or remote requests on load.

```sh
make explorer
make check-explorer
make check-listings               # Clang with its AArch64 assembler
make oracles                      # requires the MPFR development package
node explorer/test.cjs --oracles
node explorer/test.cjs --exhaustive  # optional full MPFR and block comparison
```

[build.py](build.py) reads the real certificates, checks canonical form,
machine-code digest, decoded graph, block shape and minimum-grid witnesses.
It embeds each original record verbatim as a string to preserve coefficients
larger than JavaScript's safe integer range. [arithmetic.js](arithmetic.js)
uses BigInt for a single-input evaluation and compares the two enclosing
endpoints with a separate degree-eight rational interval. The browser
never executes entry bytes. Use `make -B freeze verify` for exhaustive replay.

[listing.py](listing.py) renders the words as AArch64 instructions. The
listing check reassembles all eight displays in a freestanding object
and compares every byte with its archived entry extent. On the certificate
view, the route always uses the compiled radius for the selected input.

[test.cjs](test.cjs) checks 8,626 inputs for each build, including grid
witnesses and neighbors, binade limits, block boundaries and a seeded
sample. The [stored cross-check](../results/explorer-check.txt) used the
hashed MPFR streams. The [exhaustive run](../results/explorer-full.txt) requires both streams
and rebuilds all 256 block records with the browser arithmetic. Set
`RP_AXE=1` with axe-core installed to check for automated WCAG A and AA
findings in the main views. For a desktop and mobile browser check, install
Chrome and run the following in a disposable checkout.

```sh
npm install --prefix work/browser --ignore-scripts --no-audit --no-fund playwright-core@1.55.1 axe-core@4.10.3
RP_AXE=1 NODE_PATH="$PWD/work/browser/node_modules" node explorer/browser-test.cjs
```

Set `RP_BROWSER` to an installed Chromium executable to override Chrome.
The browser test blocks networking, checks interaction and exact downloads,
and writes review images under `work/screens/`. A manual run of Replay RP1
can also include the gallery in a collapsed log group. Run
`python3 explorer/report.py > work/screens/review.html` to collect
local screenshots in one HTML file. After a push to the project main
branch the CI runner compares the public Pages response with the checked
HTML, preview and cover.

The presentation follows a
dark instrument display with an amber boundary marker. Monospace type
keeps hexadecimal words aligned. The cover and share illustrations in
[art.cjs](art.cjs) are generated from the same correction. The share PNG
is a 1280 × 640 raster of [preview.svg](../docs/preview.svg).

[Public Sans](https://github.com/uswds/public-sans/tree/e40fcf567e44b4f5f08a658247663275fa1ad741/fonts/variable)
is embedded unmodified under the [SIL Open Font License 1.1](font/OFL.txt).
The original variable font has Git blob ID
`c747e1de8c8deadb6ba852eb9a0a7d893b8bd36f`.
