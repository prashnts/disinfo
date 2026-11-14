import json
import threading

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np


class FrameServer:
    '''A sink keeping the last frame, served as JSON at GET /frame:
    {"w", "h", "brightness", "px": [[r, g, b] 0-1, row by row from the top left]}.'''

    def __init__(self, host: str = '127.0.0.1', port: int = 4218):
        self.doc = b'{"w": 0, "h": 0, "brightness": 0, "px": []}'
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.split('?')[0] != '/frame':
                    return self.send_error(404)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(server.doc)))
                self.end_headers()
                self.wfile.write(server.doc)

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer((host, port), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def show(self, px: np.ndarray, brightness: float = 1.0):
        h, w, _ = px.shape
        self.doc = json.dumps({'w': w, 'h': h, 'brightness': brightness,
                               'px': np.round(px, 3).reshape(-1, 3).tolist()}).encode()

    def off(self):
        pass


class Tee:
    '''Several sinks as one.'''

    def __init__(self, *sinks):
        self.sinks = sinks

    def show(self, px: np.ndarray, brightness: float = 1.0):
        for s in self.sinks:
            s.show(px, brightness)

    def off(self):
        for s in self.sinks:
            s.off()
