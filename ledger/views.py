import hashlib, secrets, json, time, uuid
from datetime import timedelta
from django.conf import settings
from django.db import connection, transaction
from django.http import JsonResponse, HttpResponse
from django.middleware.csrf import get_token, rotate_token
from django.utils.timezone import now
from django.contrib.auth.hashers import check_password, make_password
import pyotp
from .models import Account, Session, Invoice, Event
from .finance import Bill, approve
from . import documents, operations as ops, registry
from .models import Vendor, ChainEntry, Delivery
from . import journal

dummy = make_password(secrets.token_urlsafe())
LIMITED = {"copilot", "bank", "pay", "match", "upload", "enrol", "order", "receipt"}


def ingest(user, supplier, raw, source=None):
    documents.scan(raw)
    try:
        pages, hidden = documents.render(raw)
    except Exception:
        raise ValueError
    row = Invoice(
        company=user.company,
        supplier=supplier,
        makers=[user.pk],
        data={"pages": len(pages)},
    )
    if source:
        row.data["delivery"] = source
    from .imaging import fingerprint

    row.data["hash"] = fingerprint(pages[0])
    documents.store(row, pages)
    if hidden:
        row.status = "Hold"
        row.data["hold"] = "instructions"
        row.issues = [
            "Possible embedded or invisible instructions. A finance admin must review this file."
        ]
    row.save()
    return row


def index(request):
    return HttpResponse(f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="csrf" content="{get_token(request)}"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Folio | Invoice workspace</title><link rel="stylesheet" href="/app.css">
    <div id="root"></div><script defer src="/app.js"></script></html>""")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def scope(user):
    with connection.cursor() as cur:
        cur.execute(
            "SELECT set_config('app.company',%s,true), set_config('app.role',%s,true), set_config('app.supplier',%s,true),set_config('app.actor',%s,true)",
            [user.company, user.role, user.supplier, str(user.pk)],
        )


def audit(user, action, target, result):
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO ledger_event(company,actor,action,target,result,at) VALUES (%s,%s,%s,%s,%s,now())",
            [
                user.company if user else "",
                user.name if user else "anonymous",
                action,
                target,
                result,
            ],
        )


def client_ip(request):
    """The proxy overwrites this header. It is ignored without TRUST_PROXY=1."""
    if settings.TRUST_PROXY:
        return request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1].strip()
    return request.META["REMOTE_ADDR"]


def limit(key, count, window=60):
    with connection.cursor() as cur:
        cur.execute(
            """INSERT INTO ledger_counter(key,hits) VALUES(%s,1)
          ON CONFLICT(key) DO UPDATE SET hits=ledger_counter.hits+1 RETURNING hits""",
            [digest(f"{key}:{int(time.time() // window)}")],
        )
        return cur.fetchone()[0] > count


def issue(request, user, deadline):
    response = JsonResponse({"ok": True})
    tokens = {}
    rotate_token(request)
    response["X-CSRFToken"] = get_token(request)
    for key, seconds in [("access", 600), ("refresh", 28800)]:
        token = secrets.token_urlsafe(40)
        tokens[key] = digest(token)
        response.set_cookie(
            key,
            token,
            max_age=seconds,
            httponly=True,
            secure=settings.CSRF_COOKIE_SECURE,
            samesite="Strict",
        )
    Session.objects.create(
        **tokens, user=user, expires=now() + timedelta(minutes=10), deadline=deadline
    )
    return response


def require(condition):
    if not condition:
        raise PermissionError


@transaction.atomic
def api(request, action):
    if action not in {
        "login",
        "logout",
        "refresh",
        "list",
        "preview",
        "upload",
        "save",
        "approve",
        "audit",
        "integrity",
        "copilot",
        "pay",
        "match",
        "bank",
        "resolve",
        "enrol",
        "order",
        "receipt",
    }:
        return HttpResponse(status=404)
    if request.method != "POST":
        return HttpResponse(status=405)
    request.actor = None
    request.target = ""
    request.tool = ""
    try:
        data = (
            request.POST
            if request.content_type == "multipart/form-data"
            else json.loads(request.body)
        )
        if not isinstance(data, dict):
            raise ValueError
        # Count per person. A refreshed session must not reset the allowance.
        person = (
            Session.objects.filter(
                access=digest(request.COOKIES.get("access", "")), expires__gt=now()
            )
            .values_list("user_id", flat=True)
            .first()
        )
        person = f"person{person}" if person else "guest" + client_ip(request)
        if (action in LIMITED and limit("sensitive" + person, 12)) or (
            action in ("pay", "enrol") and limit("code" + person, 10, 900)
        ):
            response = JsonResponse({"error": "Try again in a minute"}, status=429)
        else:
            with transaction.atomic():
                response = dispatch(request, action, data)
    except PermissionError as error:
        reason = str(error) if isinstance(error, ops.Refused) else ""
        response = JsonResponse(
            {"error": reason or "Access denied or verification failed"}, status=403
        )
    except (ValueError, TypeError, KeyError, Invoice.DoesNotExist, Vendor.DoesNotExist):
        response = JsonResponse(
            {"error": "Check the document, required fields and invoice status"},
            status=400,
        )
    except Exception as error:
        print(
            "Service failure",
            action,
            type(error).__name__,
            getattr(error, "code", None),
            flush=True,
        )
        response = JsonResponse(
            {
                "error": "Service unavailable. Ask your administrator to check configuration."
            },
            status=503,
        )
    audit(request.actor, action, request.target, response.status_code)
    if request.tool:
        audit(request.actor, request.tool, request.target, response.status_code)
    return response


def dispatch(r, action, d):
    if action == "login":
        if not all(isinstance(d.get(k, ""), str) for k in ("name", "password", "otp")):
            raise ValueError
        name = str(d.get("name", ""))[:80]
        r.actor = user = Account.objects.filter(name=name).first()
        if limit("ip" + client_ip(r), 25) or limit("user" + name, 6):
            return JsonResponse({"error": "Try again in a minute"}, status=429)
        valid = check_password(d.get("password", ""), user.password if user else dummy)
        if valid and user and user.role in ("approver", "admin"):
            step = int(time.time() // 30)
            valid = user.otp and pyotp.TOTP(user.otp).verify(
                str(d.get("otp", "")), for_time=step * 30
            )
            if valid:
                valid = Account.objects.filter(pk=user.pk, last_step__lt=step).update(
                    last_step=step
                )
        if not user or not valid:
            return JsonResponse(
                {"error": "Check credentials and current authenticator code"},
                status=401,
            )
        return issue(r, user, now() + timedelta(hours=8))
    if action == "refresh":
        session = (
            Session.objects.select_for_update()
            .filter(refresh=digest(r.COOKIES.get("refresh", "")), deadline__gt=now())
            .first()
        )
        require(session)
        r.actor = session.user
        session.delete()
        return issue(r, r.actor, session.deadline)
    session = Session.objects.filter(
        access=digest(r.COOKIES.get("access", "")),
        expires__gt=now(),
        deadline__gt=now(),
    ).first()
    if not session:
        return JsonResponse({"error": "Sign in again"}, status=401)
    user = r.actor = session.user
    scope(user)
    if action == "logout":
        session.delete()
        out = JsonResponse({})
        out.delete_cookie("access")
        out.delete_cookie("refresh")
        return out

    if action == "bank":
        if not {"supplier", "operation"} <= d.keys():
            raise ValueError
        r.target = str(d.get("supplier", ""))[:80]
        r.tool = (
            "bank_" + d["operation"]
            if d.get("operation")
            in ("request", "verify", "release", "cancel", "resend")
            else "bank_denied"
        )
        return ops.bank(user, d)
    if action == "pay":
        result = ops.pay(user, d)
        r.target = digest(d["token"])
        return result
    if action in ("enrol", "order", "receipt"):
        r.target = str(d.get("name") or d.get("order") or d.get("supplier") or "")[:80]
        return getattr(registry, action)(user, d)
    if action == "integrity":
        require(user.role == "admin")
        proof = journal.verify(user.company)
        return JsonResponse(
            dict(
                **proof,
                entries=list(
                    ChainEntry.objects.filter(position__lte=proof["checked"])
                    .order_by("-position")
                    .values("position", "event", "signature")[:100]
                ),
            )
        )
    if action == "list":
        from .inbound import address, sender

        staff = user.role != "supplier"
        invoices = list(Invoice.objects.order_by("-created").values())
        if not staff:
            # Suppliers see outcomes, not the finance team's internal notes.
            for item in invoices:
                for key in ("cleared", "released", "po_waiver"):
                    item["data"].pop(key, None)
        return JsonResponse(
            dict(
                user=user.name,
                company=user.company,
                inbox=address(user.company),
                sender=sender(user) if user.role == "supplier" else None,
                deliveries=(
                    list(
                        Delivery.objects.order_by("-received").values(
                            "received", "status", "supplier", "checks"
                        )[:30]
                    )
                    if user.role in ("admin", "clerk")
                    else []
                ),
                role=user.role,
                vendors=list(
                    Vendor.objects.values(
                        "supplier",
                        "city",
                        "pending",
                        "destination",
                        "verified",
                        "gstin",
                        *(("aliases", "orders") if staff else ()),
                    )
                ),
                invoices=invoices,
                people=(
                    list(
                        Account.objects.filter(company=user.company)
                        .order_by("role", "name")
                        .values("name", "role", "supplier")
                    )
                    if user.role == "admin"
                    else []
                ),
                suppliers=(
                    list(
                        Account.objects.filter(
                            company=user.company, role="supplier"
                        ).values_list("supplier", flat=True)
                    )
                    if user.role == "clerk"
                    else []
                ),
            )
        )
    if action == "audit":
        require(user.role == "admin")
        return JsonResponse(
            {"events": list(Event.objects.order_by("-at").values()[:250])}
        )
    if action == "upload":
        require(user.role in ("supplier", "clerk"))
        supplier = user.supplier if user.role == "supplier" else d.get("supplier")
        require(
            supplier
            and Account.objects.filter(
                company=user.company, role="supplier", supplier=supplier
            ).exists()
        )
        file = r.FILES.get("file")
        if not file or file.size > 5000000:
            raise ValueError
        raw = file.read()
        row = ingest(user, supplier, raw)
        r.target = str(row.id)
        return JsonResponse({"id": row.id})
    if action == "copilot":
        r.tool, args = documents.choose(
            str(d.get("message", ""))[:500], bool(d.get("id"))
        )
        if r.tool == "no_tool":
            return JsonResponse(
                {
                    "answer": "I can read an invoice, explain its flags, match it to an order, filter the register or prepare a payment batch."
                }
            )
        if r.tool == "filter_invoices":
            return JsonResponse({"ids": [x.pk for x in ops.select_rows(args)]})
        if r.tool == "prepare_batch":
            return ops.propose(
                user, ops.select_rows(args), args.get("day", str(ops.localdate()))
            )
        if r.tool == "match_order":
            action = "match"
            d = dict(d, order=args.get("order") or d.get("order", ""))
        if not d.get("id"):
            found = ops.find_row(args, r.tool != "show_checks")
            d = dict(d, id=str(found.pk), version=found.version)
    r.target = str(uuid.UUID(str(d.get("id"))))
    row = Invoice.objects.select_for_update().get(pk=r.target)
    if action == "preview":
        return JsonResponse({"urls": documents.preview(row)})
    require(row.version == d.get("version"))
    if action == "match":
        require(
            user.role in ("clerk", "approver")
            and row.status in ("Pending", "Review")
            and "bill" in row.data
        )
        row.data.pop("po_waiver", None)
        ops.match(row, str(d.get("order") or ""))
        row.makers = list(set(row.makers + [user.pk]))
        ops.refresh(row, user.state)
    elif action == "resolve":
        ops.resolve(user, row, d)
    elif action == "approve":
        require(user.role == "approver" and user.pk not in row.makers)
        # The vendor lock also serialises approvals that draw on the same order.
        ops.require(
            not ops.vendor_for(row, True).pending,
            "Approvals are blocked while a destination change is in progress",
        )
        require(row.status == "Pending")
        found = ops.assess(row, user.state)
        if found:
            # New evidence appeared after submission. Send it back instead of approving.
            row.issues, row.status, row.approvals = found, "Review", []
            row.data["submitted"] = True
            row.version += 1
            row.save()
            return JsonResponse({"answer": "Review", "id": row.pk})
        ops.require(
            ops.order_ready(row),
            "Match this invoice to a purchase order first, or ask a finance admin for a waiver",
        )
        approve(row, user)
        journal.append(
            user,
            "approval",
            row.pk,
            version=row.version,
            status=row.status,
            supplier=row.supplier,
            total=row.data["bill"]["total"],
            approvers=row.approvals,
        )
    elif action in ("copilot", "save"):
        require(user.role in ("clerk", "supplier", "approver", "admin"))
        if action == "copilot":
            warnings = ops.bank_warning(ops.vendor_for(row))
            if r.tool == "show_checks":
                return JsonResponse(
                    {
                        "answer": " · ".join(
                            row.issues + row.data.get("advisories", []) + warnings
                        )
                        or "No recorded issues. Status is " + row.status,
                        "id": row.pk,
                    }
                )
        require(
            user.role in ("clerk", "supplier")
            and row.status in ("Uploaded", "Review", "Pending")
        )
        order = row.data.get("match", {}).get("order")
        if action == "copilot":
            if order:
                row.data["match"]["issues"] = ["Repeat matching after extraction"]
            reading = documents.extract(row)
            # An admin release covers this file only and only the kind they reviewed.
            released = {x["kind"] for x in row.data.get("released", [])}
            suspicious = reading.suspicious or documents.commands(
                "\n".join(documents.strings(reading.bill.model_dump()))
            )
            if suspicious and "instructions" not in released:
                row.status, row.data["hold"] = "Hold", "instructions"
                row.issues = ["Suspicious instructions. Human investigation required."]
            else:
                row.data.update(reading.model_dump())
                row.data["reading"] = row.data["bill"]
                row.status, row.data["submitted"] = "Review", False
                row.data.pop("po_waiver", None)
                if order:
                    ops.match(row, order)
                ops.refresh(row, user.state)
                if (
                    reading.destination
                    not in ("ABSENT", ops.vendor_for(row).destination)
                    and "destination" not in released
                ):
                    row.status, row.data["hold"] = "Hold", "destination"
                    row.issues = [
                        "Unverified payment destination differs from registered supplier. Use callback verification.",
                        *row.issues,
                    ]
        else:
            require("bill" in row.data)
            bill = Bill.model_validate(d.get("bill"))
            if bill.model_dump() != row.data["bill"]:
                row.data.pop("po_waiver", None)
            before = [x["description"] for x in row.data["bill"]["lines"]]
            row.data["bill"] = bill.model_dump()
            row.data["due"] = (
                ops.date.fromisoformat(d["due"]).isoformat() if d.get("due") else None
            )
            ops.vendor_for(row, True)
            row.data["submitted"] = True
            # Keep a valid product mapping unless a description changed. Quantities and
            # prices are always compared again below, without another model call.
            if order and (
                not row.data["match"]["mapping"]
                or before != [x.description for x in bill.lines]
            ):
                # Saving must work while the model is unavailable.
                ops.match(row, order, ask=False)
            ops.refresh(row, user.state)
        row.approvals = []
        row.makers = list(set(row.makers + [user.pk]))
    else:
        raise PermissionError
    row.version += 1
    row.save()
    return JsonResponse({"answer": row.status, "id": row.pk})
