"""Run a dedicated SMTP receiver for one-recipient invoice submissions."""

import os, threading
from aiosmtpd.controller import Controller
from asgiref.sync import sync_to_async
from django.core.management.base import BaseCommand
from django.db import connections
from ledger.inbound import lookup, receive


def db_call(fn, *args):
    try:
        return fn(*args)
    finally:
        connections.close_all()


class Handler:
    def __init__(self, records=None):
        self.records = records

    async def handle_RCPT(self, server, session, envelope, address, rcpt_options):
        if envelope.rcpt_tos or not await sync_to_async(db_call)(lookup, address):
            return "550 Unknown or extra recipient"
        envelope.rcpt_tos.append(address)
        return "250 Accepted"

    async def handle_DATA(self, server, session, envelope):
        try:
            await sync_to_async(db_call)(
                receive,
                envelope.original_content,
                envelope.rcpt_tos[0],
                envelope.mail_from,
                session.peer[0],
                session.host_name,
                self.records,
            )
        except ValueError:
            return "550 Invalid input"
        except Exception:
            return "451 Temporary processing failure"
        return "250 Processed"


class Command(BaseCommand):
    help = "Listen for invoice email. Defaults to loopback, no public DNS."

    def handle(self, *args, **options):

        server = Controller(
            Handler(),
            hostname=os.getenv("INBOUND_BIND", "127.0.0.1"),
            port=int(os.getenv("INBOUND_PORT", "8025")),
            data_size_limit=8000000,
            auth_exclude_mechanism=["LOGIN", "PLAIN"],
        )
        server.start()
        try:
            threading.Event().wait()
        finally:
            server.stop()
