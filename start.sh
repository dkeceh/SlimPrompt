#!/bin/bash
cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    venv/bin/pip install -r requirements.txt
fi

echo "Starting SlimPrompt on port 2001 -> FreeLLMAPI (http://localhost:3001/v1)..."
venv/bin/python main.py
