#!/usr/bin/env bash
# dipanel on the limn Pi: the Unicorn HAT HD drawn from Moonraker (python -m dipanel.limn). Idempotent: run it
# again after an update. Run from the copy (deploy.sh puts it in ~/dipanel), as the user, sudo asked.
set -euo pipefail
DIR=$(cd "$(dirname "$0")/../.." && pwd)        # ~/dipanel: discore/ and dipanel/ side by side
VENV=$DIR/.venv
MOONRAKER=${MOONRAKER:-ws://127.0.0.1:7125/websocket}

echo "== SPI"
[[ -e /dev/spidev0.0 ]] || { echo "no /dev/spidev0.0: dtparam=spi=on in /boot/firmware/config.txt, reboot"; exit 1; }
id -nG | grep -qw spi || sudo usermod -aG spi "$USER"
[[ -e /dev/i2c-1 ]] || echo "no /dev/i2c-1: the Touch pHAT needs dtparam=i2c_arm=on (the panel runs without it)"
id -nG | grep -qw i2c || sudo usermod -aG i2c "$USER"

echo "== python env $VENV"
UV=$(command -v uv || echo ~/.local/bin/uv)
[[ -x $UV ]] || { echo "uv not found: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }
[[ -x $VENV/bin/python ]] || "$UV" venv -q "$VENV"
"$UV" pip install -q --python "$VENV/bin/python" -e "$DIR/discore" -e "$DIR/dipanel[unicorn,touch]"

echo "== service dipanel"
sudo tee /etc/systemd/system/dipanel.service >/dev/null <<UNIT
[Unit]
Description=dipanel: limn's Unicorn HAT HD from Moonraker
After=moonraker.service

[Service]
User=$USER
SupplementaryGroups=spi i2c
WorkingDirectory=$DIR
ExecStart=$VENV/bin/dipanel-limn --url $MOONRAKER
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now dipanel
sudo systemctl restart dipanel
systemctl --no-pager --lines=5 status dipanel || true
echo "done. Logs: journalctl -fu dipanel"
