#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
"${PYTHON:-python3}" launch.py
