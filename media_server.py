"""Read-only local demo storage on a separate host from localhost."""

import os, re
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
from django.core import signing
from django.conf import settings


def application(environ, start_response):
    try:
        key = signing.loads(environ["PATH_INFO"][1:], salt="preview", max_age=90)
        if not re.fullmatch("[0-9a-f-]{36}/[0-4]", key):
            raise ValueError
        data = (settings.ROOT / ".services" / "bucket" / key).read_bytes()
    except (OSError, ValueError, signing.BadSignature):
        start_response("403 Forbidden", [])
        return [b""]
    start_response(
        "200 OK",
        [
            ("Content-Type", "image/jpeg"),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ],
    )
    return [data]


if __name__ == "__main__":
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class Quiet(WSGIRequestHandler):
        def log_message(self, *args):
            pass

    make_server("127.0.0.1", 9010, application, handler_class=Quiet).serve_forever()
