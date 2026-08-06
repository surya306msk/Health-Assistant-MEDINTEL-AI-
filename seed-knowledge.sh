#!/usr/bin/env bash
# MedIntel AI – Seed Knowledge Script Helper

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/backend/.venv/bin/python"
SCRIPT_PATH="$SCRIPT_DIR/backend/scripts/seed_knowledge.py"

if [ -f "$VENV_PYTHON" ]; then
    echo -e "\033[0;36m[*] Running seed_knowledge.py using virtual environment...\033[0m"
    "$VENV_PYTHON" "$SCRIPT_PATH"
else
    echo -e "\033[0;33m[!] Virtual environment python not found at $VENV_PYTHON.\033[0m"
    echo -e "\033[0;36m[*] Trying system 'python' or 'python3' command...\033[0m"
    if command -v python3 &>/dev/null; then
        python3 "$SCRIPT_PATH"
    else
        python "$SCRIPT_PATH"
    fi
fi
