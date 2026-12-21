#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3.11 -m venv .venv
".venv/bin/python" -m pip install --upgrade pip
".venv/bin/python" -m pip install -r requirements.txt
".venv/bin/python" -m ipykernel install --user --name geoterra --display-name "GeoTerra Python"
echo "GeoTerra setup selesai. Jalankan ./run_mac_linux.sh untuk membuka sistem."
