"""Create a company with its first finance admin. Run with the migration identity."""

import re, secrets
import pyotp
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from ledger.models import Account


class Command(BaseCommand):
    help = "Add a company. The admin then enrols users and suppliers in the browser."

    def add_arguments(self, parser):
        parser.add_argument("company")
        parser.add_argument("state", help="Two-digit GST state code")
        parser.add_argument("admin", help="Username of the first finance admin")

    def handle(self, *args, company, state, admin, **options):
        if not re.fullmatch(r"[0-9]{2}", state) or not 1 <= int(state) <= 38:
            raise CommandError("Use a GST state code from 01 to 38")
        if Account.objects.filter(company=company).exists():
            raise CommandError("That company already exists")
        if Account.objects.filter(name=admin).exists():
            raise CommandError("That username is taken")
        password, seed = secrets.token_urlsafe(18), pyotp.random_base32()
        Account.objects.create(
            name=admin,
            password=make_password(password),
            company=company,
            state=state,
            role="admin",
            otp=seed,
        )
        self.stdout.write(f"{admin} {password} {seed}")
