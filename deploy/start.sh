#!/usr/bin/env bash
# Lokálny spustenie (VPS aj Pi): najprv harvest, potom server
set -e
cd "$(dirname "$0")/.."
python3 -m src.cli harvest || true
python3 -m src.cli heal || true
exec python3 -m src.cli serve
