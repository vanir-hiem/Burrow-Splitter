#!/bin/bash
# Splits everything in 'input' into stems in 'stems'. Double-click to run.
cd "$(dirname "$0")"
.venv/bin/python burrow_splitter.py "$@"
open stems
read -n 1 -s -r -p "Press any key to close."
