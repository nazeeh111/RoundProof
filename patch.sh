#!/bin/sh
# Build or verify an additions-only patch. No network or upstream writes.
set -eu
case "${1:---check}" in
  --write) write=1 ;;
  --check) write=0 ;;
  *) echo "usage: sh patch.sh [--write|--check]" >&2; exit 2 ;;
esac
base=$PWD
patch="$base/core-math-roundproof.patch"
mkdir -p work
root=$(mktemp -d "$base/work/patch-test.XXXXXX")
tree="$root/base"
dest=support/roundproof
mkdir -p "$tree/src/binary32/log1p" "$tree/src/binary32/expm1"
cp vendor/log1pf.c "$tree/src/binary32/log1p/"
cp vendor/expm1f.c "$tree/src/binary32/expm1/"
cd "$tree"
git init -q
test "$(git hash-object src/binary32/log1p/log1pf.c)" = 59acff34f935b17d07d1e08bce1b5ef32c1558ad
test "$(git hash-object src/binary32/expm1/expm1f.c)" = 3d13d0f2008e4a18e556248a0044989b20334e37
git add src
before=$(git write-tree)
mkdir -p "$dest/results/frozen"
cp "$base/integration.md" "$dest/README.md"
# Keep the demo that accompanied the recorded full-checkout experiment.
cp "$base/results/frozen/example.py" "$dest/example.py"
for file in .gitignore FORMAT.md GRID.md LICENSE build.py check.py livecheck.py generate.py negative.py session_test.py replay.cpp bench.c compare.cpp matrix.py llvm.py oracle.c oracle.sh tune.cpp optimize.py check_grid.py grid_test.py change.py mixed.py test-loaded.c lemmas.py rational.py cost.py cross.py; do
    cp "$base/$file" "$dest/"
done
mkdir -p "$dest/proofs/tight" "$dest/fixtures" "$dest/lemmas"
for name in log1pmx expm1mx; do
    for folder in proofs proofs/tight; do
        for suffix in .c -fast.bin -fast.json -off.bin -off.json; do
            cp "$base/$folder/$name$suffix" "$dest/$folder/"
        done
    done
    cp "$base/proofs/tight/$name.grid" "$dest/proofs/tight/"
    for suffix in -armv8.bin -O0.bin -explicit.bin -explicit.json; do
        cp "$base/fixtures/$name$suffix" "$dest/fixtures/"
    done
done
for name in enclosure guard round; do
    cp "$base/lemmas/$name.smt2" "$dest/lemmas/"
done
cp "$base/results/freeze.sha256" "$base/results/grid-freeze.sha256" "$base/results/oracles.sha256" "$dest/results/"
cp "$base/results/frozen/check.py" "$dest/results/frozen/"
sed -e 's|vendor/log1pf.c vendor/expm1f.c|../../src/binary32/log1p/log1pf.c ../../src/binary32/expm1/expm1f.c|' -e '/^# Distribution/,$d' "$base/Makefile" | sed '${/^$/d;}' > "$dest/Makefile"
git add "$dest"
git diff --cached --check "$before"
git -c core.quotePath=false diff --cached --no-renames --binary --full-index "$before" > "$root/candidate.patch"
if test "$write" = 0; then
    cmp "$root/candidate.patch" "$patch"
fi
mkdir "$root/check"
git archive "$before" | tar -x -C "$root/check"
cd "$root/check"
git init -q
git apply --check "$root/candidate.patch"
git apply "$root/candidate.patch"
git add src "$dest"
test "$(git write-tree)" = "$(git -C "$tree" write-tree)"
echo 'PASS  forward application and exact staged tree'
make -C "$dest" -B freeze verify offline-change demo
if test "$(uname -sm)" = "Darwin arm64"; then
    (cd "$dest" && python3 livecheck.py &&
        python3 optimize.py native log1pmx proofs/tight &&
        python3 optimize.py native expm1mx proofs/tight &&
        python3 change.py)
    clang -O3 -ffp-contract=off "$dest/bench.c" src/binary32/log1p/log1pf.c src/binary32/expm1/expm1f.c -o "$dest/work/bench"
    echo 'PASS  native checks and benchmark link'
    if test -f "$base/work/log1pmx.oracle" && test -f "$base/work/expm1mx.oracle"; then
        for name in log1pmx expm1mx; do
            cp "$base/work/$name.oracle" "$dest/work/"
        done
        (cd "$dest" && shasum -c results/oracles.sha256 && work/bench 2> work/trials.csv)
        echo 'PASS  in-tree benchmark and native result comparisons'
    fi
fi
git apply --reverse --check "$root/candidate.patch"
echo 'PASS  reverse applicability'
if test "$write" = 1; then
    cp "$root/candidate.patch" "$patch"
fi
