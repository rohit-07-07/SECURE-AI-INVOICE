"""Create a private, ignored key file on a trusted deployment workstation."""

from pathlib import Path
import base64, os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def create():
    key = Ed25519PrivateKey.generate()
    return {
        name: base64.b64encode(value).decode()
        for name, value in {
            "MEDIA_DATA_KEY": os.urandom(32),
            "MEDIA_PRIVATE_KEY": key.private_bytes_raw(),
            "MEDIA_PUBLIC_KEY": key.public_key().public_bytes_raw(),
        }.items()
    }


if __name__ == "__main__":
    with open(
        ".env.storage", "x", opener=lambda path, flags: os.open(path, flags, 0o600)
    ) as f:
        for name, value in create().items():
            f.write(f"{name}={value}\n")
