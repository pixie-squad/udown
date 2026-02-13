import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


ERROR_DETAIL = (
    'udownloader is not included in this repository. '
    'Deploy your own downloader service or keep using this stub.'
)


class Handler(BaseHTTPRequestHandler):
    server_version = 'udownloader-stub/1.0'

    def _send_json(self, status: int, payload: dict[str, str]) -> None:
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {'/', '/health', '/healthz'}:
            self._send_json(HTTPStatus.OK, {'status': 'ok', 'service': 'udownloader-stub'})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {'detail': 'Not found'})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != '/v1/download/by_songlink':
            self._send_json(HTTPStatus.NOT_FOUND, {'detail': 'Not found'})
            return

        content_length = int(self.headers.get('Content-Length', '0'))
        if content_length > 0:
            try:
                json.loads(self.rfile.read(content_length).decode('utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {'detail': 'Invalid JSON payload'})
                return

        self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {'detail': ERROR_DETAIL})

    def log_message(self, fmt: str, *args: object) -> None:
        print(f'{self.address_string()} - {fmt % args}')


def main() -> None:
    port = int(os.getenv('PORT', '1337'))
    server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
    print(f'udownloader-stub listening on 0.0.0.0:{port}')
    server.serve_forever()


if __name__ == '__main__':
    main()
