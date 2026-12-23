"""Read committed tenant snapshots. Only an invalidation signal leaves the server."""

import asyncio, hashlib
from django.conf import settings
from django.db import connections, transaction
from django.http import parse_cookie
from django.utils.timezone import now
from django.http.request import validate_host, split_domain_port
from asgiref.sync import sync_to_async
from .models import Session, Invoice, Vendor, Delivery
from .views import scope, audit, digest


def snapshot(token, initial=False):
    try:
        with transaction.atomic():
            session = (
                Session.objects.select_related("user")
                .filter(access=digest(token), expires__gt=now(), deadline__gt=now())
                .first()
            )
            if not session:
                return None
            user = session.user
            scope(user)
            if initial:
                audit(user, "subscribe", "invoice_status", 200)
            invoices = list(
                Invoice.objects.order_by("id").values_list("id", "version", "status")
            )
            vendors = list(
                Vendor.objects.order_by("pk").values_list(
                    "pk", "pending", "destination", "verified"
                )
            )
            delivery = (
                Delivery.objects.order_by("-id").values_list("id", flat=True).first()
                if user.role in ("admin", "clerk")
                else None
            )
            return hashlib.sha256(
                repr(
                    (user.pk, user.company, user.supplier, invoices, vendors, delivery)
                ).encode()
            ).digest()
    finally:
        connections.close_all()


async def socket(scope_info, receive, send):
    if (await receive())["type"] != "websocket.connect":
        return
    headers = dict(scope_info["headers"])
    host = headers.get(b"host", b"").decode("latin1").lower()
    origin = headers.get(b"origin", b"").decode("latin1").lower()
    expected = ("https://" if settings.CSRF_COOKIE_SECURE else "http://") + host
    token = parse_cookie(headers.get(b"cookie", b"").decode("latin1")).get("access", "")
    if (
        scope_info["path"] != "/ws/status"
        or scope_info.get("query_string")
        or origin != expected
        or not validate_host(split_domain_port(host)[0], settings.ALLOWED_HOSTS)
        or not token
    ):
        await send({"type": "websocket.close", "code": 4403})
        return
    state = await sync_to_async(snapshot, thread_sensitive=False)(token, True)
    if state is None:
        await send({"type": "websocket.close", "code": 4401})
        return
    await send({"type": "websocket.accept"})
    await send({"type": "websocket.send", "text": "ready"})
    while True:
        try:
            event = await asyncio.wait_for(receive(), timeout=1)
            if event["type"] != "websocket.disconnect":
                await send({"type": "websocket.close", "code": 4403})
            return
        except asyncio.TimeoutError:
            current = await sync_to_async(snapshot, thread_sensitive=False)(token)
            if current is None:
                await send({"type": "websocket.close", "code": 4401})
                return
            if current != state:
                await send({"type": "websocket.send", "text": "changed"})
                state = current
