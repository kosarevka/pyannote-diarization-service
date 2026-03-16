#!/usr/bin/env bash
# ===========================================================================
# EC2 Setup Script for Pyannote Diarization Service
# Run this on a fresh Ubuntu 22.04 EC2 instance (e.g. c5.xlarge)
#
# Usage:
#   chmod +x deploy/setup-ec2.sh
#   ./deploy/setup-ec2.sh <your-huggingface-token> [git-repo-url]
# ===========================================================================
set -euo pipefail

HF_TOKEN="${1:?Usage: $0 <HF_TOKEN> [GIT_REPO_URL]}"
REPO_URL="${2:-https://github.com/YOUR_USERNAME/pyannote-diarization-service.git}"
INSTALL_DIR="/opt/pyannote-diarization-service"

echo "============================================"
echo " Pyannote Diarization Service — EC2 Setup"
echo "============================================"

# -----------------------------------------------
# 1. System updates
# -----------------------------------------------
echo "[1/5] Updating system packages …"
sudo apt-get update -y && sudo apt-get upgrade -y

# -----------------------------------------------
# 2. Install Docker
# -----------------------------------------------
echo "[2/5] Installing Docker …"
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER"
    echo "  ✓ Docker installed"
else
    echo "  ✓ Docker already installed"
fi

# -----------------------------------------------
# 3. Install Docker Compose plugin
# -----------------------------------------------
echo "[3/5] Installing Docker Compose …"
if ! docker compose version &> /dev/null; then
    sudo apt-get install -y docker-compose-plugin
    echo "  ✓ Docker Compose installed"
else
    echo "  ✓ Docker Compose already installed"
fi

# -----------------------------------------------
# 4. Clone repo
# -----------------------------------------------
echo "[4/5] Cloning repository …"
if [ -d "$INSTALL_DIR" ]; then
    echo "  Directory $INSTALL_DIR already exists, pulling latest …"
    cd "$INSTALL_DIR"
    sudo git pull
else
    sudo git clone "$REPO_URL" "$INSTALL_DIR"
    cd "$INSTALL_DIR"
fi

# -----------------------------------------------
# 5. Write .env and start
# -----------------------------------------------
echo "[5/5] Configuring and starting service …"
echo "HF_TOKEN=$HF_TOKEN" | sudo tee .env > /dev/null

sudo docker compose build
sudo docker compose up -d

echo ""
echo "============================================"
echo " ✓ Deployment complete!"
echo ""
echo " Service URL:  http://$(curl -s ifconfig.me):8000"
echo " Health check: curl http://localhost:8000/health"
echo " Logs:         sudo docker compose logs -f"
echo "============================================"
