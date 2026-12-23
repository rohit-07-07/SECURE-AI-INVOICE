"""Loopback-only demonstration with a fresh DKIM signing key, no public DNS."""

import smtplib, os
from aiosmtpd.controller import Controller
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from .inbound import Handler
from ledger.inbound import address, sender
from ledger.mail_fixture import signed_mail, port
from ledger.models import Account
from fixture_pdf import sample


class Command(BaseCommand):
    help = "Deliver a synthetic signed invoice and an altered copy to a temporary loopback SMTP listener."

    def add_arguments(self, parser):
        parser.add_argument("--account", default="supplier")

    def handle(self, *args, **options):
        if (
            settings.CSRF_COOKIE_SECURE
            or os.getenv("BUCKET")
            or os.getenv("MEDIA_VOLUME")
        ):
            raise CommandError("Local demo only")
        user = Account.objects.get(role="supplier", name=options["account"])
        target = address(user.company)
        author = sender(user)
        if not target.endswith("@mail.invalid") or not author.endswith(
            "@supplier.invalid"
        ):
            raise CommandError("Requires synthetic demo addresses")
        payload = sample(
            [
                user.supplier,
                "Coimbatore, Tamil Nadu",
                "GSTIN: 33AAPFU0939F1Z2",
                "Tax Invoice MAIL-1001",
                "Date: 2026-12-12",
                "Steel bar HSN 7200 Qty 2 Price 50000 Amount 100000",
                "CGST 9000",
                "SGST 9000",
                "IGST 0",
                "Total INR 118000",
            ]
        )
        raw, records = signed_mail(target, payload, author)
        listener = Controller(Handler(records), hostname="127.0.0.1", port=port())
        listener.start()
        try:
            with smtplib.SMTP(
                "127.0.0.1", listener.port, local_hostname="localhost", timeout=30
            ) as mail:
                mail.sendmail(author, target, raw)
                mail.sendmail(
                    author,
                    target,
                    raw.replace(b"Synthetic invoice", b"Changed invoice"),
                )
        finally:
            listener.stop()
        self.stdout.write(
            "Processed two local messages. Check Invoice email as clerk or admin."
        )
