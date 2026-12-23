"""Tenant-specific authenticated chains with an independent database-maintained head."""

import json, os
from django.conf import settings
from django.db import connection
from django.utils.crypto import salted_hmac, constant_time_compare
from django.utils.timezone import now
from .models import ChainEntry, ChainHead

ZERO = "0" * 64


def lock(namespace, value):
    # The lock survives until the surrounding business transaction commits.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            [namespace + ":" + value],
        )


def sign(company, number, previous, event, entry_id):
    body = json.dumps(
        [company, number, previous, event, entry_id],
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return salted_hmac(
        "folio.journal.v1",
        body,
        secret=os.getenv("LEDGER_KEY") or settings.SECRET_KEY,
        algorithm="sha256",
    ).hexdigest()


def append(user, kind, target, **details):
    company = user.company
    lock("chain", company)
    head = ChainHead.objects.filter(company=company).first()
    position = head.position + 1 if head else 1
    previous = head.signature if head else ZERO
    event = dict(
        at=now().isoformat(),
        actor=user.name,
        action=kind,
        target=str(target),
        details=details,
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval('ledger_chainentry_id_seq')")
        entry_id = cursor.fetchone()[0]
    ChainEntry.objects.create(
        pk=entry_id,
        company=company,
        position=position,
        previous=previous,
        event=event,
        signature=sign(company, position, previous, event, entry_id),
    )


def verify(company):
    lock("chain", company)
    head = ChainHead.objects.filter(company=company).first()
    previous, count = ZERO, 0
    for row in (
        ChainEntry.objects.filter(company=company).order_by("position").iterator()
    ):
        expected = sign(company, count + 1, previous, row.event, row.pk)
        if (
            row.position != count + 1
            or row.previous != previous
            or not constant_time_compare(row.signature, expected)
        ):
            return dict(valid=False, checked=count, first_error=count + 1)
        previous = row.signature
        count += 1
    valid = (head is None and count == 0) or bool(
        head and head.position == count and head.signature == previous
    )
    return dict(valid=valid, checked=count, first_error=None if valid else count + 1)
