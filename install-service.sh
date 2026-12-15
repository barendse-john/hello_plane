#!/usr/bin/env bash
# Run RDS on a Raspberry Pi (or any Linux with systemd) without Docker: start it at boot and restart it if it stops.
# Run it once from the RDS folder: ./install-service.sh          (optional: PORT=8095 ./install-service.sh)
# Update later with: git pull && ./install-service.sh
set -euo pipefail
cd -- "$(dirname -- "$0")"
name="rds"
port="${PORT:-8000}"
host="${HOST:-127.0.0.1}"   # 127.0.0.1 = only via the Cloudflare tunnel; HOST=0.0.0.0 also opens it on your home network
project_dir="$(pwd)"
if [[ "$project_dir" == *' '* ]]; then echo 'Put RDS in a path without spaces.'; exit 1; fi
command -v python3 >/dev/null || { echo 'Install Python 3 first: sudo apt install python3 python3-venv'; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo 'RDS needs Python 3.10 or newer.'; exit 1; }

# own Python environment with the packages RDS needs (fastapi, uvicorn)
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv || { echo 'Run: sudo apt install python3-venv   and try again.'; exit 1; }
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt
mkdir -p data

unit="$HOME/.config/systemd/user/$name.service"
mkdir -p "$HOME/.config/systemd/user"
cat > "$unit" <<UNIT
[Unit]
Description=RDS demonstrator (robot delivery system)
After=network-online.target
[Service]
Type=simple
WorkingDirectory=$project_dir
Environment=RDS_DB_PATH=$project_dir/data/rds.db
Environment=RDS_TZ=Europe/Amsterdam
ExecStart=$project_dir/.venv/bin/uvicorn app.main:app --host $host --port $port --proxy-headers
Restart=on-failure
RestartSec=10
NoNewPrivileges=true
PrivateTmp=true
[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable "$name.service"
systemctl --user restart "$name.service"
# keep running after you log out (asks for your password once)
loginctl enable-linger "$USER" 2>/dev/null || sudo loginctl enable-linger "$USER" || true
sleep 3
systemctl --user status "$name.service" --no-pager | head -5
curl -s -o /dev/null -w "RDS answers on http://localhost:$port (HTTP %{http_code})\n" "http://localhost:$port/" || echo "RDS is not answering yet: journalctl --user -u $name -n 50"
