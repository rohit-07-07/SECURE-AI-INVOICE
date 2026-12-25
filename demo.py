import os, secrets, pyotp
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
load_dotenv(".env.local")
os.environ.update(
    PGUSER="postgres",
    PGPASSWORD=(
        Path(".pgpw").read_text()
        if Path(".pgpw").exists()
        else os.environ["POSTGRES_PASSWORD"]
    ),
    DJANGO_SETTINGS_MODULE="core.settings",
)
import django

django.setup()
from django.contrib.auth.hashers import make_password
from ledger.models import Account
from django.db import transaction

with transaction.atomic():
    for name, role, company, supplier in [
        ("supplier", "supplier", "Kaveri", "Lotus Steel"),
        ("second", "supplier", "Kaveri", "Arun Tools"),
        ("clerk", "clerk", "Kaveri", ""),
        ("reviewer", "approver", "Kaveri", ""),
        ("reviewer2", "approver", "Kaveri", ""),
        ("admin", "admin", "Kaveri", ""),
        ("outside", "supplier", "Other", "Lotus Steel"),
        ("other-clerk", "clerk", "Other", ""),
        ("other-reviewer", "approver", "Other", ""),
        ("other-reviewer2", "approver", "Other", ""),
        ("other-admin", "admin", "Other", ""),
    ]:
        if Account.objects.filter(name=name).exists():
            continue
        password = secrets.token_urlsafe(18)
        otp = pyotp.random_base32() if role in ("admin", "approver") else ""
        Account.objects.create(
            name=name,
            role=role,
            company=company,
            supplier=supplier,
            password=make_password(password),
            otp=otp,
            state="33",
        )
        with open(os.getenv("DEMO_FILE", ".env.demo"), "a", encoding="utf8") as file:
            print(name, password, otp, file=file)
from ledger.models import Vendor

# Synthetic registrations with valid checksums. Older local databases gain them here too.
GSTINS = {"Lotus Steel": "33AAPFU0939F1Z2", "Arun Tools": "33ABCDE1234F1Z7"}
for supplier, gstin in GSTINS.items():
    Vendor.objects.filter(supplier=supplier, gstin="").update(gstin=gstin)

for user in Account.objects.filter(role="supplier"):
    vendor, created = Vendor.objects.get_or_create(
        company=user.company,
        supplier=user.supplier,
        defaults={
            "city": "Coimbatore",
            "gstin": GSTINS[user.supplier],
            "verifier": pyotp.random_base32(),
            "orders": {
                "PO-101": [
                    {
                        "description": "Steel bar",
                        "price": "50000",
                        "ordered": "2",
                        "received": "2",
                        "receipt": "GR-101",
                    }
                ],
                "PO-102": [
                    {
                        "description": "SS bolt M8",
                        "price": "10",
                        "ordered": "100",
                        "received": "100",
                        "receipt": "GR-102",
                    }
                ],
            },
        },
    )
    if created:
        with open(os.getenv("DEMO_FILE", ".env.demo"), "a", encoding="utf8") as f:
            print("callback-" + user.name, vendor.verifier, file=f)
    if not vendor.contact and os.getenv("LOCAL") == "1":
        vendor.contact = f"{user.name}@contact.invalid"
        vendor.save(update_fields=["contact"])
