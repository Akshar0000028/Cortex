"""HTTPS-only, operator-allowlisted webhooks with DNS pinning and no redirects."""
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import socket
import ssl
from contextlib import contextmanager
from threading import Timer
from urllib.parse import urlsplit


def endpoint(url, resolver=socket.getaddrinfo, allowed_env='WEBHOOK_ALLOWED_HOSTS'):
    parts = urlsplit(url)
    allowed = {host.strip().lower() for host in os.getenv(allowed_env, '').split(',') if host.strip()}
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.fragment or parts.port not in (None, 443):
        raise ValueError('Webhook must be HTTPS on port 443 without credentials or fragments')
    if parts.hostname.lower() not in allowed:
        raise ValueError('Webhook hostname is not operator-allowlisted')
    addresses = sorted({item[4][0] for item in resolver(parts.hostname, 443, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError('Webhook DNS must resolve exclusively to public addresses')
    return parts, addresses[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host, 443, timeout=10, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host, do_handshake_on_connect=False)
            self._deadline_socket = self.sock
            self.sock.do_handshake()
        except Exception:
            self.sock.close()
            raise


@contextmanager
def deadline(connection, seconds=15):
    """Interrupt trickle responses as well as idle sockets; socket timeout alone is insufficient."""
    def interrupt():
        sock = getattr(connection, '_deadline_socket', None) or getattr(connection, 'sock', None)
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        connection.close()
    timer = Timer(seconds, interrupt)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def send(url, body, event_id, resolver=socket.getaddrinfo, connection_class=PinnedHTTPS):
    parts, address = endpoint(url, resolver)
    payload = json.dumps(body, separators=(',', ':')).encode()
    secret = os.getenv('WEBHOOK_SIGNING_SECRET', '')
    if len(secret) < 32:
        raise ValueError('Configure a webhook signing secret of at least 32 characters')
    signature = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    connection = connection_class(parts.hostname, address)
    try:
        with deadline(connection):
            connection.request('POST', (parts.path or '/') + ('?' + parts.query if parts.query else ''), body=payload, headers={'Content-Type': 'application/json', 'X-Cortex-Event-ID': event_id, 'X-Cortex-Signature': 'sha256=' + signature})
            response = connection.getresponse()
            response.read(4096)
            if not 200 <= response.status < 300:
                raise RuntimeError('Webhook returned a non-success status; redirects are forbidden')
    finally:
        connection.close()


def deliver(db, job):
    send(job.payload['url'], job.payload['event'], job.payload['event_id'])
