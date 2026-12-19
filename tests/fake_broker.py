"""Testler için tek istemcilik, çok küçük bir MQTT sunucusu."""

import json
import socket
import threading
import time


class FakeBroker:
    def __init__(self, messages=(), return_code=0, port=0, delay=0.0):
        self.messages, self.return_code, self.delay = messages, return_code, delay
        self.seen = []
        self.server = socket.create_server(("127.0.0.1", port))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        try:
            conn, _ = self.server.accept()
            with conn:
                self.seen.append(conn.recv(1024))                          # CONNECT
                conn.sendall(bytes([0x20, 2, 0, self.return_code]))        # CONNACK
                if self.return_code:
                    return
                sub = conn.recv(1024)                                      # SUBSCRIBE
                self.seen.append(sub)
                conn.sendall(bytes([0x90, 3]) + sub[2:4] + b"\x00")        # SUBACK
                for topic, values in self.messages:
                    name = topic.encode()
                    body = len(name).to_bytes(2, "big") + name + json.dumps(values).encode()
                    size = [len(body)] if len(body) < 128 else [len(body) % 128 | 0x80, len(body) // 128]
                    conn.sendall(bytes([0x30, *size]) + body)              # PUBLISH
                    time.sleep(self.delay)
                while conn.recv(1024):
                    pass
        except OSError:
            pass

    def close(self):
        self.server.close()
