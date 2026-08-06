#!/usr/bin/env bash
# MedIntel AI – Local Development Environment Setup Script

echo -e "\033[0;36m=== Setting up MedIntel AI Dev Environment ===\033[0m"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 1. Root .env setup
ROOT_ENV="$SCRIPT_DIR/.env"
ROOT_ENV_EXAMPLE="$SCRIPT_DIR/.env.example"

if [ ! -f "$ROOT_ENV" ]; then
    if [ -f "$ROOT_ENV_EXAMPLE" ]; then
        copy "$ROOT_ENV_EXAMPLE" "$ROOT_ENV" 2>/dev/null || cp "$ROOT_ENV_EXAMPLE" "$ROOT_ENV"
        echo -e "\033[0;32m[+] Created root .env from .env.example\033[0m"
    else
        echo -e "\033[0;31m[-] Root .env.example not found!\033[0m"
    fi
else
    echo -e "\033[0;33m[*] Root .env already exists\033[0m"
fi

# 2. Frontend .env.local setup
FRONTEND_ENV="$SCRIPT_DIR/frontend/.env.local"
FRONTEND_ENV_EXAMPLE="$SCRIPT_DIR/frontend/.env.local.example"

if [ ! -f "$FRONTEND_ENV" ]; then
    if [ -f "$FRONTEND_ENV_EXAMPLE" ]; then
        copy "$FRONTEND_ENV_EXAMPLE" "$FRONTEND_ENV" 2>/dev/null || cp "$FRONTEND_ENV_EXAMPLE" "$FRONTEND_ENV"
        echo -e "\033[0;32m[+] Created frontend/.env.local from .env.local.example\033[0m"
    else
        echo -e "\033[0;31m[-] frontend/.env.local.example not found!\033[0m"
    fi
else
    echo -e "\033[0;33m[*] frontend/.env.local already exists\033[0m"
fi

echo ""
echo -e "\033[0;36mNext steps:\033[0m"
echo "1. Configure your OPENAI_API_KEY in the root '.env' file."
echo "2. Start Docker infrastructure: 'docker compose up -d postgres qdrant'"
echo "3. Run seed-knowledge.sh if you want to seed guidelines."
echo -e "\033[0;36m=== Setup completed ===\033[0m"
