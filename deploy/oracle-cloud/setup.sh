#!/usr/bin/env bash
set -euo pipefail

# One-command setup for AudiConnect V8.0 on Ubuntu 22.04 / 24.04 (Google Cloud / Oracle Cloud / any VPS)
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

echo "=== [1/6] Ensuring prerequisites & checking swap for low-RAM VMs ==="
if ! command -v curl >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y curl python3
fi

MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$MEM_MB" -lt 2500 ] && [ ! -f /swapfile ]; then
  echo "Detected ${MEM_MB} MB RAM; creating 2 GB swapfile so .NET Docker build never runs out of memory..."
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "=== [2/6] Installing Docker & Tailscale ==="
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER" || true
fi
if ! command -v tailscale >/dev/null 2>&1; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
sudo systemctl enable --now docker tailscaled

echo "=== [3/6] Connecting Tailscale ==="
if ! tailscale status >/dev/null 2>&1; then
  echo "Follow the URL below to sign this cloud VM into your Tailscale account:"
  sudo tailscale up
fi
sudo tailscale set --ssh || true

TS_JSON=$(tailscale status --json)
TS_HOST=$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print(d["Self"]["DNSName"].rstrip("."))' <<< "$TS_JSON")
TS_USER=$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); uid=str(d["Self"].get("UserID","")); print(d.get("User",{}).get(uid,{}).get("LoginName",""))' <<< "$TS_JSON")
TS_NODE=$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print(d["Self"].get("HostName","audi-cloud"))' <<< "$TS_JSON")

echo "Detected Tailscale Host: ${TS_HOST}"
echo "Detected Tailscale User: ${TS_USER}"

cat > "$REPO_ROOT/.env" <<EOF
TAILSCALE_HOST=${TS_HOST}
TAILSCALE_USER_LOGIN=${TS_USER}
EOF
chmod 600 "$REPO_ROOT/.env"

echo "=== [4/6] Preparing persistent /data directory (UID 1654 for .NET app user) ==="
mkdir -p "$REPO_ROOT/data"
sudo chown -R 1654:1654 "$REPO_ROOT/data"
sudo chmod 700 "$REPO_ROOT/data"

echo "=== [5/6] Building & starting AudiConnect Docker container ==="
sudo docker compose build
if [ ! -f "$REPO_ROOT/data/remote-auth.json" ]; then
  read -r -s -p "Enter remote access password for iPhone (min 8 chars): " PW1; echo
  read -r -s -p "Confirm password: " PW2; echo
  if [ "$PW1" != "$PW2" ] || [ "${#PW1}" -lt 8 ]; then
    echo "Password mismatch or shorter than 8 characters." >&2
    exit 1
  fi
  printf '%s\n' "$PW1" | sudo docker compose run --rm -T audiconnect --set-remote-password
  unset PW1 PW2
fi
sudo docker compose up -d

echo "=== [6/6] Enabling Tailscale Funnel (HTTPS 443 -> 127.0.0.1:8080) ==="
echo "If Tailscale prints an authorization URL, open it in your browser and click Enable Funnel."
sudo tailscale funnel --bg http://127.0.0.1:8080

echo ""
echo "================================================================"
echo "  AudiConnect V8.0 is LIVE!"
echo "  iPhone URL (no VPN needed): https://${TS_HOST}/"
echo ""
echo "  First-time Audi OAuth Login (run ONCE on your Windows/Mac PC):"
echo "    ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 ${USER}@${TS_NODE}"
echo "  (Or with your cloud SSH key: ssh -i <key> -L 8080:127.0.0.1:8080 <user>@<VM_IP>)"
echo ""
echo "  Then open http://localhost:8080/ on your PC browser to sign in"
echo "  to Audi and save your 4-digit S-PIN. After that, close SSH and"
echo "  your iPhone works 24/7 even when your PC is powered off!"
echo "================================================================"
