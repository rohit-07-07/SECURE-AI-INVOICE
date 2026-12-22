"""Authenticated private volume for the dedicated preview origin."""

import os, re, base64, time, uuid
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.exceptions import InvalidSignature, InvalidTag


def secret(name):
    return base64.b64decode(os.environ[name], validate=True)


def signer():
    return Ed25519PrivateKey.from_private_bytes(secret("MEDIA_PRIVATE_KEY"))


def origin():
    value = os.environ["MEDIA_ORIGIN"]
    target = urlsplit(value)
    if (
        not target.hostname
        or value != "https://" + target.hostname
        or target.hostname in os.environ["HOSTS"].split(",")
        or "*" in os.environ["HOSTS"]
    ):
        raise ValueError("Use a dedicated HTTPS preview origin")
    return value


def location(key):
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/[0-4]", key):
        raise ValueError("Invalid page key")
    root = Path(os.environ["MEDIA_VOLUME"]).resolve(strict=True)
    target = root / key
    if target.resolve() != target:
        raise ValueError("Unsafe storage path")
    return target


def write(key, data):
    target = location(key)
    target.parent.mkdir(mode=0o700, exist_ok=True)
    nonce = os.urandom(12)
    encoded = nonce + AESGCM(secret("MEDIA_DATA_KEY")).encrypt(
        nonce, data, key.encode()
    )
    with open(
        target, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)
    ) as f:
        f.write(encoded)


def read(key):
    data = location(key).read_bytes()
    return AESGCM(secret("MEDIA_DATA_KEY")).decrypt(data[:12], data[12:], key.encode())


def link(key):
    location(key)
    message = f"{key}/{int(time.time())+90}"
    signature = base64.urlsafe_b64encode(signer().sign(message.encode())).decode()
    return f"{origin()}/{message}/{signature}"


def application(environ, start_response):
    headers = [
        ("Cache-Control", "private,no-store"),
        ("X-Content-Type-Options", "nosniff"),
        ("Referrer-Policy", "no-referrer"),
        ("Content-Security-Policy", "default-src 'none'; sandbox"),
    ]
    try:
        if (
            environ["REQUEST_METHOD"] != "GET"
            or environ.get("HTTP_HOST") != urlsplit(origin()).hostname
        ):
            raise ValueError
        message, sig = environ["PATH_INFO"][1:].rsplit("/", 1)
        key, until = message.rsplit("/", 1)
        if not 0 < int(until) - int(time.time()) <= 90:
            raise ValueError
        Ed25519PublicKey.from_public_bytes(secret("MEDIA_PUBLIC_KEY")).verify(
            base64.b64decode(sig, altchars=b"-_", validate=True), message.encode()
        )
        data = read(key)
    except (KeyError, ValueError, OSError, InvalidSignature, InvalidTag):
        start_response("403 Forbidden", headers)
        return [b""]
    start_response("200 OK", headers + [("Content-Type", "image/jpeg")])
    return [data]
