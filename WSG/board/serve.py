"""Local preview of the self-contained assembly page. No directory or hardware access."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
PORT=18302
class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/','/index.html') or self.headers.get('Host')!=f'127.0.0.1:{PORT}':
            self.send_error(404)
            return
        body=Path(__file__).with_name('index.html').read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
if __name__=='__main__':
    print(f'http://127.0.0.1:{PORT}/',flush=True)
    ThreadingHTTPServer(('127.0.0.1',PORT),Preview).serve_forever()
