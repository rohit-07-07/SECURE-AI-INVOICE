from pathlib import Path
import os, sys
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
    LOCAL="1",
    HOSTS="testserver,localhost",
)
from django.core.management import execute_from_command_line

execute_from_command_line(["manage.py", "test", "ledger", "--noinput", "-v2"])
