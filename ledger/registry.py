"""Company administration: accounts, suppliers, purchase orders and goods receipts."""

import re, secrets
from decimal import Decimal
import pyotp
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, connection, transaction
from django.http import JsonResponse
from . import journal
from .finance import Money, OrderLine, valid_gstin
from .models import Vendor
from .operations import fresh_mfa, require
from pydantic import TypeAdapter

LABEL = re.compile(r"[\w\u0900-\u0dff][\w\u0900-\u0dff ./&-]{0,59}")
quantity = TypeAdapter(Money)


def label(value):
    value = str(value or "").strip()
    require(LABEL.fullmatch(value), "Use letters, numbers, spaces and . / & - only")
    return value


def names(value):
    return [label(x) for x in str(value or "").split(",") if x.strip()][:10]


def supplier_details(d):
    gstin = str(d.get("gstin", "")).strip().upper()
    require(valid_gstin(gstin), "Enter a valid GSTIN")
    return dict(gstin=gstin, aliases=names(d.get("aliases")))


def enrol(user, d):
    """Every enrolment needs a new authenticator code. Secrets are returned once."""
    require(user.role == "admin")
    fresh_mfa(user, d.get("otp", ""))
    kind, once = d.get("kind"), {}
    try:
        with transaction.atomic():
            if kind == "user":
                name, role = str(d.get("name", "")), d.get("role")
                require(
                    re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,39}", name),
                    "Use 3 to 40 lowercase letters, numbers, dots or dashes",
                )
                require(role in ("supplier", "clerk", "approver", "admin"))
                supplier = ""
                if role == "supplier":
                    supplier = Vendor.objects.get(supplier=d.get("supplier")).supplier
                once["password"] = secrets.token_urlsafe(18)
                if role in ("approver", "admin"):
                    once["authenticator"] = pyotp.random_base32()
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT public.folio_enrol(%s,%s,%s,%s,%s)",
                        [
                            name,
                            make_password(once["password"]),
                            role,
                            supplier,
                            once.get("authenticator", ""),
                        ],
                    )
                details = dict(role=role, supplier=supplier)
            elif kind == "supplier":
                name = label(d.get("name"))
                contact = str(d.get("contact", "")).strip()
                try:
                    validate_email(contact)
                except ValidationError:
                    require(False, "Enter the independent contact email")
                once["contact_authenticator"] = pyotp.random_base32()
                details = supplier_details(d)
                Vendor.objects.create(
                    company=user.company,
                    supplier=name,
                    city=label(d.get("city")),
                    contact=contact,
                    verifier=once["contact_authenticator"],
                    **details,
                )
            elif kind == "registration":
                vendor = Vendor.objects.select_for_update().get(
                    supplier=d.get("supplier")
                )
                name, details = vendor.supplier, supplier_details(d)
                vendor.gstin, vendor.aliases = details["gstin"], details["aliases"]
                vendor.save(update_fields=["gstin", "aliases"])
            else:
                raise ValueError
    except IntegrityError:
        require(False, "That name is already in use")
    journal.append(user, "enrol_" + kind, name, **details)
    return JsonResponse(dict(name=name, once=once))


def order(user, d):
    """Clerks and admins record what was ordered. Neither role can approve invoices."""
    require(user.role in ("clerk", "admin"))
    vendor = Vendor.objects.select_for_update().get(supplier=d.get("supplier"))
    number, lines = label(d.get("order")), d.get("lines")
    require(number not in vendor.orders, "That purchase order already exists")
    require(isinstance(lines, list) and 1 <= len(lines) <= 50, "Add at least one line")
    items = [OrderLine.model_validate(x).model_dump() for x in lines]
    require(
        all(Decimal(x["price"]) > 0 and Decimal(x["ordered"]) > 0 for x in items),
        "Price and quantity must be above zero",
    )
    vendor.orders[number] = [dict(x, received="0", receipt="") for x in items]
    vendor.save(update_fields=["orders"])
    return JsonResponse({"order": number})


def receipt(user, d):
    """Add one goods receipt. Deliveries may arrive in parts, never above the order."""
    require(user.role in ("clerk", "admin"))
    vendor = Vendor.objects.select_for_update().get(supplier=d.get("supplier"))
    items, number = vendor.orders.get(d.get("order")), label(d.get("receipt"))
    amounts = d.get("quantities")
    require(items, "That purchase order does not exist")
    require(isinstance(amounts, list) and len(amounts) == len(items))
    amounts = [Decimal(quantity.validate_python(x, strict=True)) for x in amounts]
    require(any(amounts), "Enter at least one received quantity")
    for item, amount in zip(items, amounts):
        used = [x for x in item["receipt"].split(", ") if x]
        require(number not in used, "That receipt is already recorded")
        if amount:
            total = Decimal(item["received"]) + amount
            require(total <= Decimal(item["ordered"]), "Received exceeds ordered")
            item["received"] = str(total)
            item["receipt"] = ", ".join([*used, number])
    vendor.save(update_fields=["orders"])
    return JsonResponse({"order": d["order"]})
