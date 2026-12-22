import os,secrets,pyotp
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
load_dotenv('.env.local')
os.environ.update(PGUSER='postgres',PGPASSWORD=Path('.pgpw').read_text() if Path('.pgpw').exists() else os.environ['POSTGRES_PASSWORD'],DJANGO_SETTINGS_MODULE='core.settings')
import django
django.setup()
from django.contrib.auth.hashers import make_password
from ledger.models import Account
from django.db import transaction
with transaction.atomic():
    for name,role,company,supplier in [
        ('supplier','supplier','Kaveri','Lotus Steel'),('second','supplier','Kaveri','Arun Tools'),
        ('clerk','clerk','Kaveri',''),('reviewer','approver','Kaveri',''),
        ('reviewer2','approver','Kaveri',''),('admin','admin','Kaveri',''),
        ('outside','supplier','Other','Lotus Steel')]:
        if Account.objects.filter(name=name).exists():
            continue
        password=secrets.token_urlsafe(18)
        otp=pyotp.random_base32() if role in ('admin','approver') else ''
        Account.objects.create(name=name,role=role,company=company,supplier=supplier,
            password=make_password(password),otp=otp,state='33')
        with open('.env.demo','a',encoding='utf8') as file:
            file.write(f'{name} {password} {otp}\\n'.replace('\\n',chr(10)))
