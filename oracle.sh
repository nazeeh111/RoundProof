#!/bin/sh
set -eu
case "$1" in log1pmx|expm1mx) ;; *) exit 2 ;; esac
mkdir -p work/bin
exe=work/bin/oracle
precision="-DORACLE_BITS=${ORACLE_BITS:-160}"
if test -n "${MPFR_DIR:-}"; then
  clang -O3 "$precision" -DLEGACY_MPFR oracle.c -L"$MPFR_DIR" -Wl,-rpath,"$MPFR_DIR" -lmpfr -lgmp -o "$exe"
elif test "${MPFR422_LP64:-0}" = 1; then
  clang -O3 "$precision" -DMPFR422_LP64 oracle.c work/lib/libmpfr.6.dylib -o "$exe"
else
  clang -O3 "$precision" oracle.c $(pkg-config --cflags --libs mpfr) -lm -o "$exe"
fi
pids=""
for n in 0 1 2 3; do
  "$exe" "$1" $((n*2097152)) $(((n+1)*2097152)) "work/$1.part$n" &
  pids="$pids $!"
done
failed=0
for p in $pids; do wait "$p" || failed=1; done
test "$failed" = 0
cat work/"$1".part[0123] > work/"$1".tmp
test "$(wc -c < work/"$1".tmp)" -eq 33554432
mv work/"$1".tmp work/"$1".oracle
shasum -a 256 work/"$1".oracle
