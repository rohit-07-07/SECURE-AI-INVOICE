"""Use an isolated disposable local PostgreSQL database and synthetic accounts."""

import os, sys, subprocess, secrets
from pathlib import Path
import psycopg
import argparse
from psycopg import sql
from dotenv import load_dotenv

parser = argparse.ArgumentParser()
mode = parser.add_mutually_exclusive_group()
mode.add_argument(
    "--offline", action="store_true", help="Use fixed synthetic model responses"
)
mode.add_argument(
    "--level3", action="store_true", help="Exercise local email and WebSockets"
)
args = parser.parse_args()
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
        browser_script = "level3_browser.py" if args.level3 else "browser_test.py"
        if args.offline:
            env["GEMINI_API_KEY"] = ""
        for script in ["bootstrap.py", "demo.py", browser_script]:
            command = [sys.executable, script]
            if args.offline and script == browser_script:
                command.append("--offline")
            subprocess.run(command, check=True, env=env)
    finally:
        db.execute(
            sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
        )
