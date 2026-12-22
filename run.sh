#!/bin/bash
# Activate venv and run the agent
cd "$(dirname "$0")"
source venv/bin/activate
python main.py "$@"
