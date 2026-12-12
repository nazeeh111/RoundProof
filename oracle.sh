#!/bin/sh
set -eu
mkdir -p work
if test -n "${MPFR_DIR:-}"; then
  clang -O3 -DLEGACY_MPFR oracle.c -L"$MPFR_DIR" -Wl,-rpath,"$MPFR_DIR" -lmpfr -lgmp -o work/oracle
else
  clang -O3 oracle.c $(pkg-config --cflags --libs mpfr) -o work/oracle
fi
pids=""
for n in 0 1 2 3; do
  work/oracle "$1" $((n*2097152)) $(((n+1)*2097152)) "work/$1.part$n" &
  pids="$pids $!"
done
for p in $pids; do wait "$p"; done
cat work/"$1".part[0123] > work/"$1".oracle
shasum -a 256 work/"$1".oracle
