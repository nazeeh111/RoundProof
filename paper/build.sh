#!/bin/sh
# Build only the files extracted from the release archive.
set -eu
mkdir -p work output/pdf
archive=output/pdf/arxiv-source.tar.gz
tree=$(mktemp -d work/paper-build.XXXXXX)
python3 - "$archive" <<'PY'
from pathlib import Path
import gzip, sys, tarfile
with open(sys.argv[1], 'wb') as dest, gzip.GzipFile(filename='', mode='wb', fileobj=dest, mtime=0) as zipped:
    with tarfile.open(fileobj=zipped, mode='w', format=tarfile.USTAR_FORMAT) as out:
        for name in ('main.tex', 'profile.tex', 'timing.tex', 'throughput.tex'):
            path = Path('paper',name)
            entry = tarfile.TarInfo(name)
            entry.size = path.stat().st_size
            with path.open('rb') as stream:
                out.addfile(entry, stream)
PY
tar -xzf "$archive" -C "$tree"
(
    cd "$tree"
    if command -v pdflatex >/dev/null 2>&1; then
        for pass in 1 2 3; do
            pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape main.tex > "pass-$pass.log"
        done
    else
        tectonic --keep-logs main.tex
    fi
    if grep -E 'Overfull|LaTeX Warning:|Missing character|undefined references|Fatal error' main.log; then
        echo 'Inspect paper diagnostics' >&2
        exit 1
    fi
    test -s main.pdf
)
cp "$tree/main.pdf" output/pdf/kernel-certificates.pdf
echo "Built PDF from $archive in $tree"
