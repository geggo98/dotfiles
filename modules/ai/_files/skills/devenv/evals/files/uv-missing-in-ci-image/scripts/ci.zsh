#!/usr/bin/env zsh
# Build the static site for example-repo. Runs in CI as: devenv shell -- ./scripts/ci.zsh
set -euo pipefail

./scripts/build-data.py

mkdir -p public
cp -r site/* public/

# Pre-compress the data file for the web server.
zstd -19 -f public/data.json -o public/data.json.zst

echo "site built in public/"
