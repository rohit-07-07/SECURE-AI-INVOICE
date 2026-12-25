"""Local integration tests using isolated PostgreSQL, loopback SMTP and real WebSockets."""

import json, secrets, threading, time, smtplib, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import pyotp, uvicorn
from django.db import connection, connections, transaction, DatabaseError
from django.db.backends.signals import connection_created
from django.test import Client, TransactionTestCase
from django.utils.timezone import now, localdate
from websockets.sync.client import connect
from websockets.exceptions import InvalidStatus, ConnectionClosed
from aiosmtpd.controller import Controller
from . import journal, inbound, operations, views
from .models import (
    Account,
    Session,
    Invoice,
    Vendor,
    ChainEntry,
    Delivery,
    PaymentReceipt,
    Counter,
)
from .management.commands.inbound import Handler
from fixture_pdf import sample


from .mail_fixture import port, signed_mail
from .tests import current_code


class Integration(TransactionTestCase):
    def setUp(self):
        # Only fixture provisioning and deliberate corruption use the test owner.
        parent = threading.get_ident()

        def restricted(sender, connection, **kwargs):
            if threading.get_ident() != parent:
                with connection.cursor() as cursor:
                    cursor.execute("SET ROLE invoice_app")

        connection_created.connect(restricted, weak=False)
        self.addCleanup(connection_created.disconnect, restricted)
        self.users = {}
        self.tokens = {}
        for name, company, supplier, role in [
            ("one", "A", "Steel", "supplier"),
            ("two", "A", "Tools", "supplier"),
            ("other", "B", "Steel", "supplier"),
            ("alpha", "A", "", "approver"),
            ("beta", "A", "", "approver"),
            ("admin", "A", "", "admin"),
            ("outside", "B", "", "admin"),
        ]:
            u = Account.objects.create(
                name=name,
                company=company,
                supplier=supplier,
                role=role,
                state="33",
                otp=pyotp.random_base32(),
            )
            self.users[name] = u
            token = self.tokens[name] = secrets.token_urlsafe()
            Session.objects.create(
                user=u,
                access=views.digest(token),
                refresh=secrets.token_hex(32),
                expires=now() + timedelta(minutes=10),
                deadline=now() + timedelta(hours=1),
            )
        Vendor.objects.create(
            company="A",
            supplier="Steel",
            city="Chennai",
            verifier=pyotp.random_base32(),
            gstin="33AAPFU0939F1Z2",
            orders={
                "PO": [
                    dict(
                        description="Steel",
                        price="50000",
                        ordered="2",
                        received="2",
                        receipt="GR",
                    )
                ]
            },
        )
        self.invoice = Invoice.objects.create(
            company="A",
            supplier="Steel",
            status="Approved",
            makers=[self.users["one"].pk],
            approvals=[self.users[n].pk for n in ["alpha", "beta"]],
            data={"bill": {"total": "150000"}},
        )

    def request(self, name, action, data=None):
        client = Client()
        client.cookies["access"] = self.tokens[name]
        with transaction.atomic():
            connection.cursor().execute("SET LOCAL ROLE invoice_app")
            return client.post(
                "/api/" + action, data or {}, content_type="application/json"
            )

    def proposal(self, name):
        with transaction.atomic():
            connection.cursor().execute("SET LOCAL ROLE invoice_app")
            views.scope(self.users[name])
            reply = json.loads(
                operations.propose(
                    self.users[name], [self.invoice], localdate().isoformat()
                ).content
            )
        return {
            "token": reply["token"],
            "idempotency_key": reply["idempotency_key"],
            "otp": current_code(self.users[name].otp),
        }

    def race(self, requests):
        barrier = threading.Barrier(2)

        def worker(args):
            try:
                barrier.wait(timeout=5)
                return self.request(args[0], "pay", args[1])
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(worker, requests))

    def test_competing_approvers(self):
        responses = self.race(
            [(name, self.proposal(name)) for name in ("alpha", "beta")]
        )
        self.assertEqual(sorted(r.status_code for r in responses), [200, 403])
        self.assertEqual(PaymentReceipt.objects.count(), 1)
        self.assertEqual(ChainEntry.objects.count(), 1)
        self.invoice.refresh_from_db()
        self.assertEqual((self.invoice.status, self.invoice.version), ("Paid", 1))

    def test_simultaneous_retry(self):
        data = self.proposal("alpha")
        replies = self.race([("alpha", data), ("alpha", data)])
        self.assertEqual(sorted(r.json()["replayed"] for r in replies), [False, True])
        self.assertEqual(replies[0].json()["csv"], replies[1].json()["csv"])
        self.assertEqual(PaymentReceipt.objects.count(), 1)
        self.assertEqual(self.request("beta", "pay", data).status_code, 403)
        self.assertEqual(
            self.request(
                "alpha", "pay", dict(data, idempotency_key="different")
            ).status_code,
            403,
        )

    def test_chain_integrity_and_access(self):
        with transaction.atomic():
            connection.cursor().execute("SET LOCAL ROLE invoice_app")
            views.scope(self.users["alpha"])
            for kind in ("approval", "payment", "bank_request"):
                journal.append(self.users["alpha"], kind, "fixture")
            with self.assertRaises(DatabaseError), transaction.atomic():
                ChainEntry.objects.all().delete()
        self.assertTrue(self.request("admin", "integrity").json()["valid"])
        self.assertEqual(self.request("outside", "integrity").json()["entries"], [])
        self.assertEqual(self.request("one", "integrity").status_code, 403)
        for number in (1, 2, 3):
            for change in ("edit", "delete", "id"):
                with transaction.atomic():
                    q = ChainEntry.objects.filter(position=number)
                    if change == "edit":
                        q.update(event={"amount": "changed"})
                    elif change == "id":
                        q.update(id=100000 + number)
                    else:
                        q.delete()
                    proof = self.request("admin", "integrity").json()
                    self.assertEqual(
                        (proof["valid"], proof["first_error"]), (False, number)
                    )
                    transaction.set_rollback(True)

    def test_smtp_pipeline(self):
        recipient = inbound.address("A")
        raw, records = signed_mail(recipient, sample(["Test invoice"]))
        checks = inbound.authenticate(
            raw,
            "supplier.invalid",
            "one@supplier.invalid",
            "127.0.0.1",
            "localhost",
            records,
        )
        self.assertTrue(all(checks.values()), checks)
        controller = Controller(Handler(records), hostname="127.0.0.1", port=port())
        controller.start()
        self.addCleanup(controller.stop)
        with tempfile.TemporaryDirectory() as temp, self.settings(
            ROOT=Path(temp)
        ), smtplib.SMTP(
            "127.0.0.1", controller.port, local_hostname="localhost"
        ) as mail:
            for _ in range(2):
                mail.sendmail("one@supplier.invalid", recipient, raw)
            self.assertEqual(Delivery.objects.get().status, "Accepted")
            self.assertEqual(Invoice.objects.count(), 2)
            self.assertEqual(
                Invoice.objects.get(status="Uploaded").makers, [self.users["one"].pk]
            )
            forged = (
                b"Authentication-Results: forged; spf=pass; dkim=pass; dmarc=pass\r\n"
                + raw.replace(b"Synthetic invoice", b"Changed invoice")
            )
            mail.sendmail("one@supplier.invalid", recipient, forged)
            self.assertFalse(Delivery.objects.get(status="Flagged").checks["dkim"])
            mail.sendmail("one@supplier.invalid", inbound.address("B"), raw)
            self.assertEqual(
                Delivery.objects.filter(company="B", status="Flagged").count(), 1
            )
            bad, txt = signed_mail(recipient, b"not an invoice")
            records.update(txt)
            mail.sendmail("one@supplier.invalid", recipient, bad)
            self.assertEqual(Delivery.objects.filter(status="Rejected").count(), 1)
            self.assertEqual(Invoice.objects.count(), 2)
        self.assertEqual(self.request("one", "list").json()["deliveries"], [])
        self.assertEqual(len(self.request("admin", "list").json()["deliveries"]), 3)

    def test_sender_checks(self):
        raw, records = signed_mail(inbound.address("A"), sample(["Test"]))
        for field, domain in [
            ("spf", "supplier.invalid"),
            ("dkim", "demo._domainkey.supplier.invalid"),
            ("dmarc", "_dmarc.supplier.invalid"),
        ]:
            altered = dict(records)
            del altered[domain]
            checks = inbound.authenticate(
                raw,
                "supplier.invalid",
                "one@supplier.invalid",
                "127.0.0.1",
                "localhost",
                altered,
            )
            self.assertFalse(checks[field], field)

    def test_live_scope(self):
        from core.asgi import application

        number = port()
        server = uvicorn.Server(
            uvicorn.Config(
                application,
                host="127.0.0.1",
                port=number,
                ws="websockets-sansio",
                lifespan="off",
                log_level="error",
            )
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            host = f"localhost:{number}"

            def subscribe(name, path="", origin=None):
                return connect(
                    f"ws://{host}/ws/status" + path,
                    origin=origin or "http://" + host,
                    proxy=None,
                    additional_headers={
                        "Cookie": "access=" + self.tokens.get(name, "bad")
                    },
                    open_timeout=3,
                    close_timeout=2,
                )

            for user, path, origin in [
                ("one", "?company=B", None),
                ("one", "", "http://different.invalid"),
                ("bad", "", None),
            ]:
                with self.assertRaises(InvalidStatus):
                    subscribe(user, path, origin)
            with subscribe("one") as own, subscribe("two") as different, subscribe(
                "other"
            ) as foreign:
                for stream in [own, different, foreign]:
                    self.assertEqual(stream.recv(timeout=3), "ready")
                Invoice.objects.filter(pk=self.invoice.pk).update(status="Paid")
                self.assertEqual(own.recv(timeout=4), "changed")
                for stream in [different, foreign]:
                    with self.assertRaises(TimeoutError):
                        stream.recv(timeout=0.3)
                Session.objects.filter(user=self.users["one"]).delete()
                with self.assertRaises(ConnectionClosed):
                    own.recv(timeout=4)
        finally:
            server.should_exit = True
            thread.join(timeout=5)

    def test_approval_and_bank_entries(self):
        # Use a valid pending document and the real API transition, no model calls.
        bill = dict(
            supplier="Steel",
            address="Chennai",
            gstin="33AAPFU0939F1Z2",
            number="T1",
            date="2026-12-12",
            lines=[
                dict(
                    description="steel",
                    hsn="7200",
                    quantity="2",
                    price="50000",
                    amount="100000",
                )
            ],
            cgst="9000",
            sgst="9000",
            igst="0",
            total="118000",
        )
        Invoice.objects.update(
            status="Pending",
            approvals=[],
            data={
                "bill": bill,
                "match": dict(order="PO", mapping=[0], issues=[], percent="2"),
            },
        )
        for n, actor in enumerate(("alpha", "beta")):
            response = self.request(
                actor, "approve", {"id": str(self.invoice.pk), "version": n}
            )
            self.assertEqual(response.status_code, 200)
        Vendor.objects.update(contact="c@example.invalid")
        self.assertEqual(
            self.request(
                "one",
                "bank",
                {
                    "operation": "request",
                    "supplier": "Steel",
                    "destination": "SIM-RESERVE",
                },
            ).status_code,
            200,
        )
        self.assertEqual(
            self.request(
                "admin", "bank", {"operation": "cancel", "supplier": "Steel"}
            ).status_code,
            200,
        )
        proof = self.request("admin", "integrity").json()
        self.assertTrue(proof["valid"])
        self.assertEqual(
            [e["event"]["action"] for e in proof["entries"]],
            ["bank_cancel", "bank_request", "approval", "approval"],
        )

    def test_offline_mail_command(self):
        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as temp, self.settings(ROOT=Path(temp)):
            call_command("mail_demo", account="one")
        self.assertEqual(
            sorted(Delivery.objects.values_list("status", flat=True)),
            ["Accepted", "Flagged"],
        )

    def test_injection_upload_outcomes(self):
        from security_checks import hidden_samples
        from django.core.files.uploadedfile import SimpleUploadedFile

        with tempfile.TemporaryDirectory() as temp, self.settings(ROOT=Path(temp)):
            for i, raw in enumerate(hidden_samples()):
                # The allowance is per person, so clear it as the test owner.
                if i % 10 == 0:
                    Counter.objects.all().delete()
                client = Client()
                client.cookies["access"] = self.tokens["one"]
                with transaction.atomic():
                    connection.cursor().execute("SET LOCAL ROLE invoice_app")
                    response = client.post(
                        "/api/upload", {"file": SimpleUploadedFile("test.pdf", raw)}
                    )
                    self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Invoice.objects.filter(status="Hold", approvals=[]).count(), 20
        )
        self.assertEqual(Invoice.objects.filter(status="Paid").count(), 0)
        self.assertFalse(ChainEntry.objects.exists())
        self.assertFalse(PaymentReceipt.objects.exists())
        self.assertEqual(Vendor.objects.get().destination, "SIM-PRIMARY")
