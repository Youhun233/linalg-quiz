"""带缓存的静态服务器：给图片加长缓存、给文本加 gzip。

隧道带宽有限，重复访问时靠浏览器缓存可以完全省掉下载。
"""
from __future__ import annotations

import gzip
import mimetypes
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8123

GZIP_TYPES = {"text/html", "text/css", "application/javascript",
              "text/javascript", "application/json", "image/svg+xml"}
LONG_CACHE = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".ico", ".woff2"}


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        path = self.path.split("?", 1)[0]
        suffix = Path(path).suffix.lower()
        if suffix in LONG_CACHE:
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        path = self.translate_path(self.path)
        ctype = self.guess_type(path)
        if ctype in GZIP_TYPES and Path(path).is_file():
            data = Path(path).read_bytes()
            if "gzip" in (self.headers.get("Accept-Encoding") or ""):
                body = gzip.compress(data, 6)
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return _Bytes(body)
        return super().send_head()

    def guess_type(self, path):
        ctype, _ = mimetypes.guess_type(path)
        return ctype or "application/octet-stream"

    def log_message(self, fmt, *args):
        pass  # 静音，避免日志刷屏


class _Bytes:
    """让 send_head 可以返回内存字节流。"""

    def __init__(self, data: bytes):
        self._data = data

    def read(self, n: int = -1):
        data, self._data = self._data, b""
        return data

    def close(self):
        pass


if __name__ == "__main__":
    handler = partial(Handler, directory=str(ROOT))
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), handler)
    print(f"serving {ROOT} on 0.0.0.0:{PORT}", flush=True)
    httpd.serve_forever()