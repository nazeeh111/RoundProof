#!/bin/sh
# Build a binary-safe Git patch against a minimal projection of the pinned mirror.
# Input work/README.md is the exact upstream README. No full checkout required.
set -eu
base=$PWD
tree=$(mktemp -d "$base/work/patch.XXXXXX")
mkdir -p "$tree/src/binary32/log1p" "$tree/src/binary32/expm1"
cp work/README.md "$tree/"
cp vendor/log1pf.c "$tree/src/binary32/log1p/"
cp vendor/expm1f.c "$tree/src/binary32/expm1/"
cd "$tree"
git init -q
test "$(git hash-object README.md)" = 238abe7db16b5faae228d68d7e3b4ae40d2e5553
test "$(git hash-object src/binary32/log1p/log1pf.c)" = 59acff34f935b17d07d1e08bce1b5ef32c1558ad
test "$(git hash-object src/binary32/expm1/expm1f.c)" = 3d13d0f2008e4a18e556248a0044989b20334e37
git add README.md src
before=$(git write-tree)
cat >> README.md <<'DOC'

## Experimental certificate replay

[RoundProof](support/roundproof/README.md) checks machine code for two
small-argument residuals on a single binary32 binade. Run
`make -C support/roundproof verify` for offline replay. No public API or
default build uses these partial routines.
DOC
dest=support/roundproof
mkdir -p "$dest/results/frozen"
for file in .gitignore FORMAT.md README.md LICENSE Makefile PAPER.md CONTRIBUTING.md PATCH.md example.py build.py check.py livecheck.py generate.py negative.py replay.cpp bench.c compare.cpp matrix.py llvm.py oracle.c oracle.sh; do
    cp "$base/$file" "$dest/"
done
cp -R "$base/proofs" "$dest/"
cp "$base/results/bench.csv" "$base/results/bench-repeat.csv" "$base/results/matrix.txt" "$base/results/timing.txt" "$base/results/mpfr.txt" "$dest/results/"
cp "$base/results/"*.sha256 "$dest/results/"
cp "$base/results/frozen/check.py" "$dest/results/frozen/"
sed 's|vendor/log1pf.c vendor/expm1f.c|../../src/binary32/log1p/log1pf.c ../../src/binary32/expm1/expm1f.c|' "$base/Makefile" > "$dest/Makefile"
git add README.md "$dest"
git diff --cached --check "$before"
git diff --cached --binary --full-index "$before" > "$base/core-math-roundproof.patch"
check=$(mktemp -d "$base/work/test.XXXXXX")
git archive "$before" | tar -x -C "$check"
cd "$check"
git init -q
git apply --check "$base/core-math-roundproof.patch"
git apply "$base/core-math-roundproof.patch"
make -C "$dest" freeze native
clang -O3 -ffp-contract=off "$dest/bench.c" src/binary32/log1p/log1pf.c src/binary32/expm1/expm1f.c -o "$dest/work/bench"
git apply --reverse --check "$base/core-math-roundproof.patch"
echo 'Forward application, native checks, benchmark link and reverse check passed.'
