#!/bin/sh
# Collect the page, the Python package and the examples into _site.
set -eu
cd "$(dirname "$0")/.."
rm -rf _site
mkdir -p _site/edge_validator _site/examples
cp web/index.html web/bridge.py _site/
cp src/edge_validator/*.py _site/edge_validator/
cp examples/*.csv _site/examples/
