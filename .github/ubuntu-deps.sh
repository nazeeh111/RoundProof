#!/bin/sh
# These runner dependencies come from Ubuntu. Third-party package indexes
# installed on hosted runner images are unnecessary for these jobs.
set -eu
ubuntu_packages() {
    source=/etc/apt/sources.list.d/ubuntu.sources
    if test -s "$source"; then
        set -- -o "Dir::Etc::sourcelist=$source" -o Dir::Etc::sourceparts=- "$@"
    fi
    sudo apt-get -o Acquire::Retries=3 "$@"
}
ubuntu_packages update
ubuntu_packages install -y --no-install-recommends "$@"
