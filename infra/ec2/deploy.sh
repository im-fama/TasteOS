#!/usr/bin/env bash
# Runs on the server (called by GitHub Actions over SSH, or by hand)
set -euo pipefail
cd ~/TasteOS
git pull --ff-only
docker compose up -d --build
docker compose ps
