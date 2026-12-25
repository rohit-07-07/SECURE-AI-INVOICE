import uuid
from django.db import models as m


class Account(m.Model):
    name = m.CharField(max_length=80, unique=True)
    password = m.TextField()
    company = m.CharField(max_length=80)
    state = m.CharField(max_length=2)
    supplier = m.CharField(max_length=80, blank=True)
    role = m.CharField(max_length=12)
    otp = m.TextField(blank=True)
    last_step = m.BigIntegerField(default=0)


class Session(m.Model):
    user = m.ForeignKey(Account, on_delete=m.CASCADE)
    access = m.CharField(max_length=64, unique=True)
    refresh = m.CharField(max_length=64, unique=True)
    expires = m.DateTimeField()
    deadline = m.DateTimeField()


class Invoice(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    company = m.TextField()
    supplier = m.TextField()
    makers = m.JSONField(default=list)
    approvals = m.JSONField(default=list)
    status = m.TextField(default="Uploaded")
    data = m.JSONField(default=dict)
    issues = m.JSONField(default=list)
    created = m.DateTimeField(auto_now_add=True)
    version = m.IntegerField(default=0)


class Event(m.Model):
    company = m.TextField()
    actor = m.TextField()
    action = m.TextField()
    target = m.TextField()
    result = m.IntegerField()
    at = m.DateTimeField(auto_now_add=True)


class Counter(m.Model):
    key = m.TextField(primary_key=True)
    hits = m.IntegerField(default=0)


class Vendor(m.Model):
    company = m.TextField()
    supplier = m.TextField()
    city = m.TextField()
    gstin = m.CharField(max_length=15, blank=True)
    aliases = m.JSONField(default=list)
    destination = m.TextField(default="SIM-PRIMARY")
    pending = m.TextField(blank=True)
    verified = m.DateTimeField(null=True)
    contact = m.EmailField(blank=True)
    challenge = m.CharField(max_length=64, blank=True)
    attempts = m.PositiveSmallIntegerField(default=0)
    sent_at = m.DateTimeField(null=True)
    verifier = m.TextField()
    last_step = m.BigIntegerField(default=0)
    orders = m.JSONField(default=dict)

    class Meta:
        unique_together = [("company", "supplier")]


class ChainEntry(m.Model):
    company = m.TextField()
    position = m.PositiveBigIntegerField()
    event = m.JSONField()
    previous = m.CharField(max_length=64)
    signature = m.CharField(max_length=64)

    class Meta:
        unique_together = [("company", "position")]


class ChainHead(m.Model):
    company = m.TextField(primary_key=True)
    position = m.PositiveBigIntegerField()
    signature = m.CharField(max_length=64)


class PaymentReceipt(m.Model):
    company = m.TextField()
    identifier = m.UUIDField()
    actor = m.BigIntegerField()
    request_hash = m.CharField(max_length=64)
    csv = m.TextField()
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("company", "identifier")]


class Delivery(m.Model):
    company = m.TextField()
    supplier = m.TextField()
    message = m.CharField(max_length=64)
    checks = m.JSONField()
    status = m.TextField()
    received = m.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("company", "message")]
