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
from .finance import Bill, approve, validate
from . import documents, operations as ops
from .models import Vendor, ChainEntry, Delivery
from . import journal

dummy = make_password(secrets.token_urlsafe())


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
        row.issues = ["Possible embedded instructions. Refer to finance."]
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


def limit(key, count):
    with connection.cursor() as cur:
        cur.execute(
            """INSERT INTO ledger_counter(key,hits) VALUES(%s,1)
          ON CONFLICT(key) DO UPDATE SET hits=ledger_counter.hits+1 RETURNING hits""",
            [digest(key + str(int(time.time() // 60)))],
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
        if action in ("copilot", "bank", "pay", "match", "upload") and limit(
            "sensitive" + digest(request.COOKIES.get("access", "")), 12
        ):
            response = JsonResponse({"error": "Try again in a minute"}, status=429)
        else:
            with transaction.atomic():
                response = dispatch(request, action, data)
    except PermissionError:
        response = JsonResponse(
            {"error": "Access denied or verification failed"}, status=403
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
        if limit("ip" + r.META["REMOTE_ADDR"], 25) or limit("user" + name, 6):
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
                        "supplier", "city", "pending", "destination", "verified"
                    )
                ),
                invoices=list(Invoice.objects.order_by("-created").values()),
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
        r.tool, args = documents.choose(str(d.get("message", ""))[:500])
        if r.tool == "filter_invoices":
            return JsonResponse({"ids": [x.pk for x in ops.select_rows(args)]})
        if r.tool == "prepare_batch":
            return ops.propose(
                user, ops.select_rows(args), args.get("day", str(ops.localdate()))
            )
        if r.tool == "match_order":
            action = "match"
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
        issues = ops.match(row, str(d.get("order", "")))
        row.makers = list(set(row.makers + [user.pk]))
        row.issues = (
            validate(Bill.model_validate(row.data["bill"]), user.state)
            + ops.fraud(row)
            + issues
        )
        row.approvals = []
        if row.issues:
            row.status = "Review"
    elif action == "approve":
        require(not ops.vendor_for(row, True).pending and not ops.fraud(row))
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
                        or "No recorded issues. Status is " + row.status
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
            if (
                reading.suspicious
                or reading.destination == "UNVERIFIED"
                or (
                    reading.destination != "ABSENT"
                    and reading.destination != ops.vendor_for(row).destination
                )
            ):
                row.status = "Hold"
                row.issues = [
                    (
                        "Suspicious instructions. Human investigation required."
                        if reading.suspicious
                        else "Unverified payment destination differs from registered supplier. Use callback verification."
                    )
                ]
            else:
                row.data.update(reading.model_dump())
                row.status = "Review"
                row.issues = validate(reading.bill, user.state) + ops.fraud(row)
                if order:
                    row.issues += ops.match(row, order)
        else:
            require("bill" in row.data)
            bill = Bill.model_validate(d.get("bill"))
            row.data["bill"] = bill.model_dump()
            row.data["due"] = (
                ops.date.fromisoformat(d["due"]).isoformat() if d.get("due") else None
            )
            ops.vendor_for(row, True)
            row.issues = validate(bill, user.state) + ops.fraud(row)
            if order:
                row.issues += ops.match(row, order)
            row.status = "Review" if row.issues else "Pending"
        row.approvals = []
        row.makers = list(set(row.makers + [user.pk]))
    else:
        raise PermissionError
    row.version += 1
    row.save()
    return JsonResponse({"answer": row.status})
