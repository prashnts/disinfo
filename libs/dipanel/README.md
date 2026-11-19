# dipanel

discore on small standalone panels: its own draw loop, no Redis, no disinfo server. For now one panel:
**limn's UI**, a Unicorn HAT HD (16 × 16) on the limn Pi, drawn from Moonraker.

## Set up the Pi

1. `/boot/firmware/config.txt`: `dtparam=spi=on` (the HAT), `dtparam=i2c_arm=on` (Touch pHAT, optional). Reboot.
2. uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`
3. From the laptop: `libs/dipanel/deploy/deploy.sh pi@<limn-pi>` (or set `$DIPANEL_HOST`; SSH options in `$DIPANEL_SSH`).
   It copies `libs/discore` + `libs/dipanel` to `~/dipanel`, then runs `install.sh` there: spi/i2c groups,
   venv, `dipanel.service` (`dipanel-limn --url ws://127.0.0.1:7125/websocket`). Run it again to update.
4. Logs: `journalctl -fu dipanel`. The frame: `curl localhost:4218/frame` (the plot UI mirrors it).

limn's side (Klipper extension, `_UI` macro, `UI_DEMO`) is in limn's `docs/leds.md`.

## Develop

    uv sync && uv run pytest
    uv run python -m dipanel.limn --fake all --png /tmp/limn16.png    # no HAT
    uv run python -m dipanel.limn --strip ~/limn-shot/ui-<date>        # film strips of every scenario

Layout and states: `src/dipanel/limn/view.py` (docstring); colours and shapes: `styles.py`;
scenarios: `fake.py`; touch pads: `buttons.py`.
