#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x ".venv/bin/python" ]]; then
  echo "Virtual environment .venv belum wujud. Ikut langkah pemasangan dalam README.md."
  exit 1
fi
exec ".venv/bin/python" app.py
