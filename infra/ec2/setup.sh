#!/usr/bin/env bash
# Run ONCE on a fresh Ubuntu 24.04 EC2 instance:  bash infra/ec2/setup.sh
set -euo pipefail
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker "$USER"
sudo systemctl enable --now docker
# 2 GB swap so training does not get OOM-killed on the 8 GB box
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi
[ -d ~/TasteOS ] || git clone https://github.com/im-fama/TasteOS.git ~/TasteOS
[ -f ~/TasteOS/.env ] || cp ~/TasteOS/.env.example ~/TasteOS/.env
echo "Done. Log out and back in (docker group), edit ~/TasteOS/.env, then: bash ~/TasteOS/infra/ec2/deploy.sh"
