"""Isolated DKIM fixture for local tests and the demo command."""

import base64, socket, dkim
from email.message import EmailMessage
from email import policy
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def signed_mail(recipient, attachment, author="one@supplier.invalid"):
    msg = EmailMessage(policy=policy.SMTP)
    msg["From"] = author
    msg["To"] = recipient
    msg["Subject"] = "Synthetic invoice"
    msg.set_content("Synthetic only")
    msg.add_attachment(
        attachment, maintype="application", subtype="pdf", filename="invoice.pdf"
    )
    raw = msg.as_bytes()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    pub = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    records = {
        "supplier.invalid": ["v=spf1 ip4:127.0.0.1 -all"],
        "_dmarc.supplier.invalid": ["v=DMARC1; p=reject"],
        "demo._domainkey.supplier.invalid": [
            "v=DKIM1; k=rsa; p=" + base64.b64encode(pub).decode()
        ],
    }
    signature = dkim.sign(
        raw,
        b"demo",
        b"supplier.invalid",
        priv,
        include_headers=[b"from", b"to", b"subject", b"content-type"],
    )
    return signature + raw, records
