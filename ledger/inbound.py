"""Trusted SMTP-envelope intake. Never accept authentication results from message headers."""

import hashlib, ipaddress, json, os
from types import SimpleNamespace
from email import policy
from email.parser import BytesParser
import dkim, spf
from django.db import connection, transaction
from django.utils.crypto import salted_hmac
from .models import Account, Delivery
from . import journal


def address(company):
    local = salted_hmac("company-inbox", company, algorithm="sha256").hexdigest()[:24]
    return (
        "invoices-" + local + "@" + os.getenv("INBOUND_DOMAIN", "mail.invalid").lower()
    )


def sender(account):
    directory = json.loads(os.getenv("SUPPLIER_EMAILS") or "{}")
    return directory.get(account.name, account.name + "@supplier.invalid").lower()


def lookup(recipient):
    companies = Account.objects.order_by().values_list("company", flat=True).distinct()
    return next((c for c in companies if address(c) == recipient.lower()), None)


def authenticate(raw, domain, envelope, peer, helo, records):
    """Strict local policy requires aligned SPF AND DKIM and an explicit DMARC record."""
    checks = dict(spf=False, dkim=False, dmarc=False)
    if records is None and os.getenv("INBOUND_LIVE_DNS") != "1":
        records = {}

    def txt(key):
        key = key.lower().rstrip(".")
        if records is not None:
            return [v.encode("ascii") for v in records.get(key, [])]
        import dns.resolver

        return [
            b"".join(r.strings) for r in dns.resolver.resolve(key, "TXT", lifetime=4)
        ]

    def dkim_dns(key, **kwargs):
        found = txt(key.decode("ascii"))
        return found[0] if len(found) == 1 else None

    try:
        query = spf.query(
            i=str(ipaddress.ip_address(peer)),
            s=envelope,
            h=helo,
            timeout=4,
            querytime=8,
        )
        if records is not None:
            query.dns = lambda name, qtype, *args, **kw: (
                [(value,) for value in txt(name)] if qtype == "TXT" else []
            )
        checks["spf"] = query.check()[0] == "pass" and envelope.lower().endswith(
            "@" + domain
        )
    except Exception:
        pass  # Any incomplete authentication result is quarantined.
    try:
        verifier = dkim.DKIM(raw, timeout=4)
        sig, headers, _ = verifier.verify_headerprep(0)
        checks["dkim"] = bool(
            sig[b"d"].decode("ascii").lower() == domain
            and b"l" not in sig
            and b"to" in headers
            and verifier.verify(dnsfunc=dkim_dns)
        )
    except Exception:
        pass
    try:
        policies = [v for v in txt("_dmarc." + domain) if v.startswith(b"v=DMARC1;")]
        if len(policies) == 1:
            pairs = [
                p.strip().split(b"=", 1) for p in policies[0].split(b";") if p.strip()
            ]
            fields = dict(pairs)
            checks["dmarc"] = bool(
                len(fields) == len(pairs)
                and fields.get(b"p") in (b"none", b"quarantine", b"reject")
                and (checks["spf"] or checks["dkim"])
            )
    except Exception:
        pass
    return checks


def receive(raw, recipient, envelope, peer, helo, records=None):
    from .views import ingest, audit

    if not 0 < len(raw) <= 8000000:
        raise ValueError("Invalid message size")
    company = lookup(recipient)
    if not company:
        raise ValueError("Unknown recipient")
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    identity = ""
    try:
        if (
            len(msg.get_all("From", [])) == len(msg.get_all("To", [])) == 1
            and not msg.defects
        ):
            (author,) = msg["From"].addresses
            (to,) = msg["To"].addresses
            if (
                not msg["From"].defects
                and not msg["To"].defects
                and to.addr_spec.lower() == recipient.lower()
            ):
                identity = author.addr_spec.lower()
    except (ValueError, AttributeError):
        pass
    matches = [
        user
        for user in Account.objects.filter(company=company, role="supplier")
        if sender(user) == identity
    ]
    user = (
        matches[0]
        if len(matches) == 1 and identity and identity == envelope.lower()
        else None
    )
    checks = (
        authenticate(raw, identity.rsplit("@", 1)[-1], envelope, peer, helo, records)
        if user
        else dict(spf=False, dkim=False, dmarc=False)
    )
    checks["registered"] = bool(user)
    digest = hashlib.sha256(
        (b"verified:" if all(checks.values()) else b"flagged:") + raw
    ).hexdigest()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                "SELECT set_config('app.company',%s,true),set_config('app.role','clerk',true)",
                [company],
            )
        journal.lock("mail", company + digest)
        known = Delivery.objects.filter(company=company, message=digest).first()
        if known:
            return known.status
        status = "Flagged"
        if all(checks.values()):
            try:
                with transaction.atomic():
                    parts = [
                        p
                        for p in msg.walk()
                        if p.get_content_disposition() == "attachment"
                    ]
                    if not 1 <= len(parts) <= 5 or any(p.is_multipart() for p in parts):
                        raise ValueError
                    for p in parts:
                        blob = p.get_payload(decode=True)
                        if not blob or p.defects:
                            raise ValueError
                        row = ingest(user, user.supplier, blob, digest)
                        audit(user, "mail_document", str(row.id), 201)
                status = "Accepted"
            except (ValueError, TypeError):
                status = "Rejected"
        Delivery.objects.create(
            company=company,
            message=digest,
            supplier=user.supplier if user else "Unknown",
            checks=checks,
            status=status,
        )

        audit(
            SimpleNamespace(company=company, name="mail-gateway"),
            "email_" + status.lower(),
            digest,
            201 if status == "Accepted" else 403,
        )
        return status
