"""Validate both Compose files using generated placeholders, with no daemon or deployment."""

import os, secrets, subprocess, shutil
from pathlib import Path

cli = Path(".services/docker-compose.exe")
command = [str(cli.resolve())] if cli.exists() else ["docker", "compose"]
env = {
    **os.environ,
    **{
        name: secrets.token_urlsafe(50)
        for name in "LEDGER_KEY INBOUND_DOMAIN SUPPLIER_EMAILS SECRET_KEY PGPASSWORD POSTGRES_PASSWORD GEMINI_API_KEY MEDIA_DATA_KEY MEDIA_PRIVATE_KEY MEDIA_PUBLIC_KEY SMTP_PASSWORD".split()
    },
    "INBOUND_DOMAIN": "mail.invalid",
    "SUPPLIER_EMAILS": "{}",
    "PGHOST": "db.invalid",
    "PGDATABASE": "folio",
    "HOSTS": "app.invalid",
    "MEDIA_ORIGIN": "https://media.invalid",
    "SMTP_HOST": "mail.invalid",
    "SMTP_USER": "service",
    "SMTP_FROM": "test@example.invalid",
    "DB_CA_FILE": "./README.md",
}
for config in ["compose.yaml", "compose.production.yaml"]:
    subprocess.run(
        command + ["--env-file", ".env.example", "-f", config, "config", "--quiet"],
        env=env,
        check=True,
    )
    print(config, "validated")
