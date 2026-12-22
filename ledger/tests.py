import io, secrets, pyotp
from unittest.mock import patch
from django.db import connection
from django.test import TestCase, Client
from django.contrib.auth.hashers import make_password
from PIL import Image
from .models import Account, Invoice, Vendor
from .finance import Bill, validate, valid_gstin
from .documents import render, scan


class Security(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = secrets.token_urlsafe()
        hashed = make_password(cls.password)
        cls.people = {}
        for name, role, company, supplier in [
            ("s", "supplier", "One", "Alpha"),
            ("other", "supplier", "One", "Beta"),
            ("foreign", "supplier", "Two", "Alpha"),
            ("a", "approver", "One", ""),
            ("b", "approver", "One", ""),
            ("c", "clerk", "One", ""),
            ("admin", "admin", "One", ""),
        ]:
            cls.people[name] = Account.objects.create(
                name=name,
                role=role,
                company=company,
                state="27",
                supplier=supplier,
                password=hashed,
                otp=pyotp.random_base32(),
            )
        cls.vendor = Vendor.objects.create(
            company="One",
            supplier="Alpha",
            city="Mumbai",
            verifier=pyotp.random_base32(),
            orders={
                "PO": [
                    dict(
                        description="Steel",
                        ordered="2",
                        received="2",
                        price="50000",
                        receipt="GR",
                    )
                ]
            },
        )
        cls.bill = dict(
            supplier="Alpha",
            address="Mumbai",
            gstin="27AAPFU0939F1ZV",
            number="A1",
            date="2026-01-01",
            lines=[
                dict(
                    description="Steel",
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
        cls.row = Invoice.objects.create(
            company="One",
            supplier="Alpha",
            status="Pending",
            makers=[cls.people["s"].pk],
            data={"bill": cls.bill, "pages": 1},
        )

    def setUp(self):
        connection.cursor().execute("SET LOCAL ROLE invoice_app")

    def post(self, action, **data):
        return self.client.post("/api/" + action, data, content_type="application/json")

    def login(self, name):
        self.client = Client()
        self.assertEqual(
            self.post(
                "login",
                name=name,
                password=self.password,
                otp=pyotp.TOTP(self.people[name].otp).now(),
            ).status_code,
            200,
        )

    def test_rls(self):
        self.assertFalse(Invoice.objects.exists())
        for name in ("foreign", "other"):
            self.login(name)
            self.assertEqual(self.post("list").json()["invoices"], [])
            self.assertEqual(self.post("preview", id=str(self.row.id)).status_code, 400)
        self.login("s")
        self.assertEqual(len(self.post("list").json()["invoices"]), 1)
        self.assertEqual(self.post("audit").status_code, 403)

    def test_two_approvers(self):
        self.login("a")
        self.assertEqual(
            self.post("approve", id=str(self.row.id), version=0).json()["answer"],
            "Pending",
        )
        self.assertEqual(
            self.post("approve", id=str(self.row.id), version=1).status_code, 403
        )
        self.login("b")
        self.assertEqual(
            self.post("approve", id=str(self.row.id), version=1).json()["answer"],
            "Approved",
        )

    def test_maker(self):
        self.login("a")
        self.post("list")
        Invoice.objects.update(makers=[self.people["a"].pk])
        self.assertEqual(
            self.post("approve", id=str(self.row.id), version=0).status_code, 403
        )

    def test_mfa_audit(self):
        self.assertEqual(
            self.post("login", name="admin", password=self.password).status_code, 401
        )
        self.login("admin")
        self.assertTrue(self.post("audit").json()["events"])
        self.assertEqual(
            self.post(
                "login",
                name="admin",
                password=self.password,
                otp=pyotp.TOTP(self.people["admin"].otp).now(),
            ).status_code,
            401,
        )

    def test_refresh(self):
        self.login("s")
        old = self.client.cookies["refresh"].value
        self.assertEqual(self.post("refresh").status_code, 200)
        self.client.cookies["refresh"] = old
        self.assertEqual(self.post("refresh").status_code, 403)

    @patch("ledger.views.time")
    def test_limit(self, clock):
        clock.time.return_value = 1200
        for _ in range(6):
            self.assertEqual(self.post("login", name="s", password="").status_code, 401)
        self.assertEqual(self.post("login", name="s", password="").status_code, 429)

        clock.time.return_value = 1260
        self.assertEqual(self.post("login", name="s", password="").status_code, 401)

    def test_csrf(self):
        self.client = Client(enforce_csrf_checks=True)
        self.assertEqual(self.post("login").status_code, 403)

    def test_math(self):
        self.assertTrue(valid_gstin(self.bill["gstin"]))
        self.assertFalse(validate(Bill(**self.bill), "27"))
        self.assertTrue(validate(Bill(**self.bill), "33"))
        self.assertTrue(validate(Bill(**dict(self.bill, total="1")), "27"))

    def test_images(self):
        for fmt in ("JPEG", "PNG"):
            buf = io.BytesIO()
            Image.new("RGB", (30, 30)).save(buf, fmt)
            self.assertEqual(len(render(buf.getvalue())[0]), 1)
        with self.assertRaises(OSError):
            render(b"<html>")
        with self.assertRaises(ValueError):
            scan(bytes(5000001))

    def test_tool_boundary(self):
        self.login("s")
        with patch(
            "ledger.documents.generate",
            return_value={"functionCall": {"name": "approve"}},
        ):
            self.assertEqual(
                self.post(
                    "copilot", message="approve", id=str(self.row.id), version=0
                ).status_code,
                403,
            )
        self.assertEqual(self.post("list").json()["invoices"][0]["approvals"], [])

    def test_fraud(self):
        from .operations import fraud

        self.login("s")
        self.post("list")
        self.row.data["hash"] = "f" * 16
        self.row.status = "Approved"
        self.row.save()
        other = Invoice.objects.create(
            company="One", supplier="Alpha", data=self.row.data
        )
        evidence = str(fraud(other))
        for key in ("image distance", "same number", "same total"):
            self.assertIn(key, evidence)
        other.data["bill"]["lines"][0]["price"] = "80000"
        self.assertIn("historical", str(fraud(other)))

    def test_matching(self):
        self.login("c")
        self.assertEqual(
            self.post("match", id=str(self.row.pk), version=0, order="PO").json()[
                "answer"
            ],
            "Pending",
        )
        self.row.data["bill"]["lines"][0]["price"] = "90000"
        self.row.save(update_fields=["data"])
        self.assertEqual(
            self.post("match", id=str(self.row.pk), version=1, order="PO").json()[
                "answer"
            ],
            "Review",
        )
        self.row.refresh_from_db()
        self.assertIn("expected 50000", str(self.row.issues))

    def test_bank(self):
        from django.utils.timezone import now
        from datetime import timedelta

        self.login("s")
        self.assertEqual(
            self.post(
                "bank", operation="request", supplier="Alpha", destination="SIM-RESERVE"
            ).status_code,
            200,
        )
        self.assertEqual(
            self.post("bank", operation="verify", supplier="Alpha", otp="").status_code,
            403,
        )
        self.login("admin")
        self.assertEqual(
            self.post(
                "bank",
                operation="verify",
                supplier="Alpha",
                otp=pyotp.TOTP(self.vendor.verifier).now(),
            ).status_code,
            200,
        )
        self.assertEqual(
            self.post("bank", operation="release", supplier="Alpha").status_code, 403
        )
        Vendor.objects.update(verified=now() - timedelta(hours=49))
        self.assertEqual(
            self.post("bank", operation="release", supplier="Alpha").status_code, 200
        )

    def test_payment(self):
        from django.utils.timezone import localdate

        self.login("a")
        self.post("list")
        Invoice.objects.update(
            status="Approved", approvals=[self.people["a"].pk, self.people["b"].pk]
        )
        with patch(
            "ledger.documents.choose",
            return_value=("prepare_batch", {"day": str(localdate())}),
        ):
            token = self.post("copilot", message="prepare").json()["token"]
        code = pyotp.TOTP(self.people["a"].otp).now()
        self.assertEqual(self.post("pay", token=token, otp=code).status_code, 403)
        Account.objects.filter(name="a").update(last_step=0)
        self.assertEqual(self.post("pay", token=token + "x", otp=code).status_code, 403)
        self.assertIn(
            "SIM-PRIMARY", self.post("pay", token=token, otp=code).json()["csv"]
        )
        Account.objects.filter(name="a").update(last_step=0)
        self.assertEqual(self.post("pay", token=token, otp=code).status_code, 403)

    def test_filters(self):
        self.login("c")
        with patch(
            "ledger.documents.choose",
            return_value=(
                "filter_invoices",
                {"minimum": 50000, "city": "Mumbai", "unpaid": True},
            ),
        ):
            self.assertEqual(
                self.post("copilot", message="filter").json()["ids"], [str(self.row.id)]
            )
        self.login("s")
        with patch("ledger.documents.choose", return_value=("prepare_batch", {})):
            self.assertEqual(self.post("copilot", message="prepare").status_code, 403)

    def test_paid_immutable(self):
        self.login("s")
        self.post("list")
        Invoice.objects.update(status="Paid")
        self.assertEqual(
            self.post(
                "save", id=str(self.row.id), version=0, bill=self.bill
            ).status_code,
            403,
        )
        self.assertEqual(Invoice.objects.get().status, "Paid")

    def test_pending_cannot_be_approved_by_editor(self):
        self.login("c")
        self.post("save", id=str(self.row.id), version=0, bill=self.bill)
        self.assertIn(self.people["c"].pk, Invoice.objects.get().makers)
        self.assertEqual(
            self.post("approve", id=str(self.row.id), version=1).status_code, 403
        )

    def test_unverified_destination(self):
        from .finance import Reading

        reading = Reading(
            bill=Bill(**self.bill),
            confidence={},
            suspicious=False,
            destination="SIM-RESERVE",
        )
        self.login("s")
        with patch("ledger.documents.choose", return_value=("read_invoice", {})), patch(
            "ledger.documents.extract", return_value=reading
        ):
            self.assertEqual(
                self.post(
                    "copilot", id=str(self.row.id), version=0, message="Read"
                ).json()["answer"],
                "Hold",
            )
        self.assertEqual(
            self.post(
                "save", id=str(self.row.id), version=1, bill=self.bill
            ).status_code,
            403,
        )

    def test_small_invoice(self):
        from .finance import approve

        self.row.data["bill"].update(cgst="0", sgst="0", total="100000")
        approve(self.row, self.people["a"])
        self.assertEqual(self.row.status, "Approved")

    def test_injection_pdfs(self):
        from security_checks import hidden_cases

        self.assertEqual(hidden_cases(), 20)

    def test_audit_write_protection(self):
        from django.db import DatabaseError, transaction

        self.login("admin")
        self.post("audit")
        with self.assertRaises(DatabaseError), transaction.atomic():
            connection.cursor().execute("UPDATE ledger_event SET result=0")

    def test_tamil_storage(self):
        self.login("s")
        self.bill["address"] = "கோயம்புத்தூர்"
        self.bill["lines"][0]["description"] = "இரும்பு கம்பி"
        self.post("save", id=str(self.row.id), version=0, bill=self.bill)
        self.assertEqual(
            self.post("list").json()["invoices"][0]["data"]["bill"], self.bill
        )

    def test_controlled_metrics(self):
        """Fixed labelled cases including one legitimate repeat amount."""
        from .operations import fraud, match
        from copy import deepcopy

        self.login("c")
        self.post("list")
        self.row.data["hash"] = "ffffffffffffffff"
        self.row.status = "Approved"
        self.row.save()
        cases = [
            ("A1", "90000", "0", "50000", True),
            ("A2", "118000", "0", "50000", False),
            ("A3", "90000", "fffffffffffffffe", "50000", True),
            ("A4", "90000", "0", "70000", True),
            ("A5", "90000", "0", "51000", False),
            ("A6", "70000", "0", "50000", False),
        ]
        scores = []
        duplicate_hits = []
        for number, total, fingerprint, price, label in cases:
            data = deepcopy(self.row.data)
            data["bill"].update(number=number, total=total)
            data["bill"]["lines"][0]["price"] = price
            data["hash"] = fingerprint
            row = Invoice(
                company="One", supplier="Alpha", data=data, created=self.row.created
            )
            evidence = fraud(row)
            scores.append((bool(evidence), label))
            duplicate_hits.append(
                any(
                    "image distance" in reason
                    or "same number" in reason
                    or "same total" in reason
                    for reason in evidence
                )
            )
        self.assertEqual(duplicate_hits, [True, True, True, False, False, False])
        self.assertEqual(scores.count((True, True)), 3)
        self.assertEqual(scores.count((True, False)), 1)
        self.assertEqual(scores.count((False, True)), 0)
        for qty, price, expected in [
            ("2", "50000", True),
            ("2", "50999", True),
            ("3", "50000", False),
            ("2", "52000", False),
        ]:
            row.data["bill"]["lines"][0].update(quantity=qty, price=price)
            self.assertEqual(not match(row, "PO"), expected)

    def test_signed_preview_expiration(self):
        from django.core import signing
        from media_server import application

        with patch("django.core.signing.time.time", return_value=1000):
            signed = signing.dumps(f"{self.row.pk}/0", salt="preview")
        for path, at in ((signed + "x", 1001), (signed, 1091)):
            status = []
            with patch("django.core.signing.time.time", return_value=at), patch(
                "pathlib.Path.read_bytes", return_value=b"private"
            ):
                body = application(
                    {"PATH_INFO": "/" + path}, lambda code, headers: status.append(code)
                )
                self.assertEqual(status, ["403 Forbidden"])
                self.assertEqual(body, [b""])

    def test_gstin_and_line_tampering(self):
        self.assertFalse(valid_gstin("27AAPFU0939F1ZA"))
        self.bill["lines"][0]["quantity"] = "1"
        self.assertIn("Line 1", str(validate(Bill(**self.bill), "27")))

    def test_due_week_combined(self):
        from .operations import select_rows
        from datetime import timedelta
        from django.utils.timezone import localdate

        self.login("c")
        self.post("list")
        filters = dict(minimum=50000, city="Mumbai", unpaid=True, week=True)
        for offset, expected in [(0, 1), (7, 0), (-7, 0)]:
            self.row.data["due"] = str(localdate() + timedelta(days=offset))
            self.row.save(update_fields=["data"])
            self.assertEqual(len(select_rows(filters)), expected)
