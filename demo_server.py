"""Serve the UI concept only, without credentials or access to application data."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

STATIC = Path(__file__).resolve().parent / 'static'


class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ('/', '/demo'):
            self.path = '/mvp-demo.html'
        elif path.startswith('/static/'):
            self.path = path.removeprefix('/static')
        else:
            self.send_error(404)
            return
        super().do_GET()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()


if __name__ == '__main__':
    print('MVP preview: http://127.0.0.1:8000/demo', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8000), PreviewHandler).serve_forever()
