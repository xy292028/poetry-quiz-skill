#!/usr/bin/env python3
"""把一条视频用本地 HTTP 服务暴露给视频号发布页（页面内 fetch 用）。

响应带 CORS 头（Access-Control-Allow-Origin: *），否则 https 页面 fetch 会被拦。

用法:
    python serve_video.py "<video.mp4>" [--port 8765] [--name video.mp4]

浏览器端:
    fetch('http://127.0.0.1:8765/video.mp4?t=' + Date.now())

放到后台跑（Windows PowerShell）:
    $p = Start-Process python -ArgumentList "serve_video.py","<video>","--port","8765" -WindowStyle Hidden -PassThru
用完 Stop-Process -Id $p.Id
"""

import argparse
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def make_handler(video_path, name):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
            self.send_header("Cache-Control", "no-store")

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _serve(self, send_body):
            if urlparse(self.path).path != "/" + name:
                self.send_response(404)
                self._cors()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            size = os.path.getsize(video_path)
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(size))
            self._cors()
            self.end_headers()
            if not send_body:
                return
            with open(video_path, "rb") as f:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        break

        def do_GET(self):
            self._serve(True)

        def do_HEAD(self):
            self._serve(False)

        def log_message(self, fmt, *args):
            sys.stderr.write("[serve_video] " + (fmt % args) + "\n")

    return Handler


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser(description="Local CORS HTTP server for one video file")
    ap.add_argument("video", help="absolute path to the mp4")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--name", default="video.mp4")
    a = ap.parse_args()

    video = os.path.abspath(a.video)
    if not os.path.isfile(video):
        sys.exit("video not found: " + video)
    if os.path.basename(a.name) != a.name or not a.name:
        sys.exit("--name must be a bare file name")

    srv = Server(("127.0.0.1", a.port), make_handler(video, a.name))
    print(
        "serving %s (%d bytes) at http://127.0.0.1:%d/%s"
        % (video, os.path.getsize(video), a.port, a.name),
        flush=True,
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()