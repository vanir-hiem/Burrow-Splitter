#!/bin/bash
# Opens the Burrow Splitter window. Double-click to run.
cd "$(dirname "$0")"
exec .venv/bin/python burrow_splitter_gui.py
