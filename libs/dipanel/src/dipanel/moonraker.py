import json
import time
import threading

import websocket


class Moonraker:
    '''Live Klipper status from Moonraker's websocket (disinfo's MoonrakerWS, one process, no xbus).

    Moonraker pushes what changed, merged into `status`. Reconnects by itself; `live` is
    False until it has a status, `klippy` False while Klipper's host is gone.
    '''

    def __init__(self, url: str, objects: dict[str, list | None], api_key: str | None = None):
        self.url, self.objects = url, objects
        self.status: dict[str, dict] = {}
        self.live, self.klippy = False, True
        self.changed_at = time.monotonic()
        self.ws = websocket.WebSocketApp(
            url, header={'X-Api-Key': api_key} if api_key else None,
            on_open=lambda ws: self.subscribe(), on_message=self.on_message, on_close=self.on_close)
        threading.Thread(target=self.ws.run_forever, kwargs=dict(reconnect=5, ping_interval=20),
                         daemon=True).start()

    def subscribe(self):
        self.ws.send(json.dumps({'jsonrpc': '2.0', 'method': 'printer.objects.subscribe',
                                 'params': {'objects': self.objects}, 'id': 1}))

    def on_close(self, *args):
        self.live = False

    def merge(self, status: dict):
        for name, fields in status.items():
            self.status.setdefault(name, {}).update(fields)
        self.changed_at = time.monotonic()

    def on_message(self, ws, msg):
        match json.loads(msg):
            case {'id': 1, 'result': {'status': status}}:
                self.status = {}
                self.merge(status)
                self.live = self.klippy = True
            case {'method': 'notify_status_update', 'params': [status, *_]}:
                self.merge(status)
            case {'method': 'notify_klippy_ready'}:
                self.subscribe()
            case {'method': 'notify_klippy_disconnected'}:
                self.klippy = False
                self.changed_at = time.monotonic()

    def script(self, gcode: str):
        '''Runs G-code (printer.gcode.script); the answer isn't waited for.'''
        self._id = getattr(self, '_id', 100) + 1
        self.ws.send(json.dumps({'jsonrpc': '2.0', 'method': 'printer.gcode.script',
                                 'params': {'script': gcode}, 'id': self._id}))

    def get(self, name: str, field: str, default=None):
        return self.status.get(name, {}).get(field, default)
