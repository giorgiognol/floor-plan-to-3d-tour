#!/bin/sh
# The whole chain: plan, downloads, house, light, files for the web.
#   ./build.sh [samples] [pixels]     quick test: ./build.sh 16 512
set -e
cd "$(dirname "$0")"
BLENDER="${BLENDER:-blender}"
python3 scripts/plan.py
python3 scripts/fetch.py
python3 scripts/textures.py
rm -rf build/bake web/data/baked.json
"$BLENDER" -b --factory-startup --python-exit-code 1 --python scripts/house.py
"$BLENDER" -b build/house.blend --python-exit-code 1 --python scripts/bake.py -- "${1:-256}" "${2:-2048}"
python3 scripts/pack.py
echo "Done. Start it with: python3 -m http.server 8000 -d web"
