#!/bin/sh
# Compare the public project page with a clean checkout after Pages publishes.
# Do not use secrets or execute content received from the web.
set -eu
site=https://nazeeh111.github.io/RoundProof/
revision=$(git rev-parse HEAD)
mkdir -p work/site
for file in index.html preview.png cover.svg; do
    case "$file" in index.html) path='' ;; *) path="$file" ;; esac
    attempt=1
    while :; do
        # Vary the query so a cached pre-deployment response can expire.
        if curl --proto '=https' -fsS --max-time 20 \
            -o "work/site/$file" "$site$path?revision=$revision&try=$attempt" &&
            cmp -s "docs/$file" "work/site/$file"; then
            echo "PASS  public $site$path matches $revision"
            shasum -a 256 "work/site/$file"
            break
        fi
        if [ "$attempt" -ge 24 ]; then
            echo "Missing or stale Pages asset $file" >&2
            exit 1
        fi
        attempt=$((attempt+1))
        sleep 10
    done
done
