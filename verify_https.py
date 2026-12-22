"""Local production-configuration test. No real credentials, DNS or external service."""

import os, ssl, tempfile, threading, secrets, subprocess, sys, http.client, uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from wsgiref.simple_server import make_server, WSGIRequestHandler
from urllib.parse import urlsplit
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from storage_keys import create
from ledger import vault


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def check(folder):
    os.environ.update(
        create(),
        LOCAL="0",
        MEDIA_VOLUME=str(folder),
        MEDIA_ORIGIN="https://localhost",
        HOSTS="app.invalid",
        PGSSLMODE="verify-full",
        SECRET_KEY=secrets.token_urlsafe(64),
        PGPASSWORD=secrets.token_urlsafe(),
        TRUST_PROXY="1",
        HSTS_SUBDOMAINS="1",
        HSTS_PRELOAD="1",
    )
    subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        check=True,
    )
    from core.wsgi import application
    from django.test import Client
    from ledger.documents import render, store, preview
    from types import SimpleNamespace

    client = Client()
    assert client.get("/", HTTP_HOST="app.invalid").status_code == 301
    response = client.get("/", HTTP_HOST="app.invalid", secure=True)
    assert (
        response.status_code == 200
        and response.cookies["csrftoken"]["secure"]
        and response.cookies["csrftoken"]["httponly"]
    )
    assert response["Strict-Transport-Security"].startswith("max-age=31536000")
    private = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    stamp = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(private.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(stamp - timedelta(minutes=1))
        .not_valid_after(stamp + timedelta(minutes=15))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
        )
        .sign(private, hashes.SHA256())
    )
    certfile = folder / "test.pem"
    keyfile = folder / "test.key"
    certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    keyfile.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile, keyfile)
    trust = ssl.create_default_context(cafile=str(certfile))
    row = SimpleNamespace(id=uuid.uuid4(), data={"pages": 1})
    pages, hidden = render(Path("examples/steel.pdf").read_bytes())
    store(row, pages)
    path = urlsplit(preview(row)[0]).path
    # The preview process has only the public verification key and data key.
    del os.environ["MEDIA_PRIVATE_KEY"]
    with make_server("127.0.0.1", 0, vault.application, handler_class=Quiet) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for uri, code in [
                (path, 200),
                (path.replace("/0/", "/1/"), 403),
                ("/", 403),
            ]:
                conn = http.client.HTTPSConnection(
                    "localhost", server.server_port, context=trust, timeout=5
                )
                conn.request("GET", uri, headers={"Host": "localhost"})
                response = conn.getresponse()
                assert response.status == code and "no-store" in response.getheader(
                    "Cache-Control"
                )
                assert response.read() == (pages[0] if code == 200 else b"")
                conn.close()
        finally:
            server.shutdown()
            thread.join()
    print("HTTPS preview, denial, secure cookies and redirect passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        check(Path(root))
