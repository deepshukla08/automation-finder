#!/usr/bin/env bash
# Install the validator and unpack the node parameter schemas of the n8n version the generator targets.
set -euo pipefail
cd "$(dirname "$0")"
N8N_VERSION=2.49.9
npm install --no-audit --no-fund
rm -rf .defs .tmp && mkdir -p .defs .tmp
for pkg in n8n-nodes-base @n8n/n8n-nodes-langchain; do
  tgz=$(npm pack "$pkg@$N8N_VERSION" --pack-destination .tmp --silent | tail -n 1)
  name=$(basename "$pkg")
  mkdir -p ".tmp/$name" && tar -xzf ".tmp/$tgz" -C ".tmp/$name"
  mv ".tmp/$name/package/dist/node-definitions" ".defs/$name"
done
rm -rf .tmp
echo '{"type":"commonjs"}' > .defs/package.json  # the schema files are CommonJS
echo "ready: node check.mjs <workflow.json>..."
