"""Use an isolated disposable local PostgreSQL database and synthetic accounts."""

import os, sys, subprocess, secrets
from pathlib import Path
import psycopg
from psycopg import sql
from dotenv import load_dotenv

load_dotenv(".env.local")
name = "folio_test_" + secrets.token_hex(6)
folder = Path(".services") / name
folder.mkdir(parents=True)
env = dict(
    os.environ,
    PGDATABASE=name,
    DEMO_OUTBOX=str(folder / "mail"),
    DEMO_FILE=str(folder / "accounts"),
    LOCAL="1",
)
with psycopg.connect(
    user="postgres",
    host="127.0.0.1",
    port=55439,
    dbname="postgres",
    password=Path(".pgpw").read_text(),
    autocommit=True,
) as db:
    db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        browser_script = (
            "level3_browser.py" if "--level3" in sys.argv else "browser_test.py"
        )
        for script in ["bootstrap.py", "demo.py", browser_script]:
            subprocess.run([sys.executable, script], check=True, env=env)
    finally:
        db.execute(
            sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
        )
