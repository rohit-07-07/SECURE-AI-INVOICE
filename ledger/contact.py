"""Deliver a request-specific challenge only to a pre-enrolled contact."""

import json, secrets
from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.utils.crypto import salted_hmac, constant_time_compare
from django.utils.timezone import now


def digest(v, code):
    return salted_hmac(
        "destination",
        json.dumps(
            [
                v.pk,
                v.company,
                v.supplier,
                v.destination,
                v.pending,
                v.sent_at.isoformat(),
                code,
            ]
        ),
        algorithm="sha256",
    ).hexdigest()


def deliver(v):
    if not v.contact or (v.sent_at and now() < v.sent_at + timedelta(minutes=1)):
        raise PermissionError
    validate_email(v.contact)
    if not settings.CSRF_COOKIE_SECURE and not v.contact.endswith(".invalid"):
        raise PermissionError
    if settings.CSRF_COOKIE_SECURE and not settings.EMAIL_USE_TLS:
        raise PermissionError
    code = f"{secrets.randbelow(10**8):08d}"
    v.sent_at = now()
    v.challenge = digest(v, code)
    v.attempts = 0
    body = (
        f"{v.company} / {v.supplier}\nRequested simulation change from {v.destination} to {v.pending}.\n"
        "Only disclose this code on a verified callback to your finance administrator if you authorized this exact change. "
        "It expires in ten minutes.\n" + code
    )
    if (
        send_mail(
            "Folio destination verification",
            body,
            settings.DEFAULT_FROM_EMAIL,
            [v.contact],
        )
        != 1
    ):
        raise RuntimeError("Delivery failed")


def valid(v, code):
    return (
        v.sent_at
        and now() < v.sent_at + timedelta(minutes=10)
        and v.attempts < 5
        and constant_time_compare(v.challenge, digest(v, str(code)))
    )
