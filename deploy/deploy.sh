#!/usr/bin/env bash
# JEDEN príkaz na čistom Ubuntu 22.04: bash deploy.sh
set -euo pipefail

APP_DIR=/opt/iptv-system
if [ "$(id -u)" != "0" ]; then echo "Spusti ako root: sudo bash deploy.sh"; exit 1; fi

apt-get update
apt-get install -y python3 python3-pip python3-venv curl ufw

# Používateľ beží bez root
id -u iptv &>/dev/null || useradd -r -s /usr/sbin/nologin iptv

mkdir -p "$APP_DIR"
cp -r "$(dirname "$0")"/../* "$APP_DIR"/ 2>/dev/null || true
cd "$APP_DIR"

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p data
chown -R iptv:iptv "$APP_DIR"

# Firewall: von 8090, dnu nič pokiaľ nie je tunnel
ufw allow 8090/tcp || true

# systemd
cp deploy/iptv.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now iptv

# HTTPS: Cloudflare tunnel (bonus, bez otvorenia portu)
# cloudflared tunnel --url http://localhost:8090
echo "Hotovo. Panel beží na http://<server>:8090"
echo "Admin token: cat $APP_DIR/data/panel.secret"
